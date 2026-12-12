import argparse
import subprocess
import os
import re
import sys
import shutil
import threading
from pathlib import Path
from datetime import datetime
from html import escape
from time import monotonic, sleep
from concurrent.futures import ThreadPoolExecutor, as_completed

from src.career_response import BOARD_UNAVAILABLE_EXIT_CODE
from src.collectors import COLLECTORS


SCRIPTS = tuple(collector for collector in COLLECTORS if collector.enabled)

STYLE_PATH = "static/style.css"
TEMPLATE_PATH = "templates/jobhunt_template.html"
OUTPUT_DIR = "output/"
HTML_OUTPUT = OUTPUT_DIR + "jobhunt_results.html"
ARCHIVE_DIR = OUTPUT_DIR + "archives"
COLLECTOR_DIR = Path(OUTPUT_DIR, "washington", "collectors")
MAX_CONCURRENT_COLLECTORS = 8
SCRIPT_TIMEOUT = 120  # 2 minutes in seconds
MAX_RETRIES = 3  # Total attempts for retryable failures

def collector_dir(collector):
    return COLLECTOR_DIR / collector.key


def run_script(collector, all_current=False):
    """Run one collector in its own state directory."""
    work_dir = collector_dir(collector)
    work_dir.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, str(Path("src/collectors.py").resolve()), collector.key]
    if all_current:
        command.append("--all-current")
    result = subprocess.run(
        command,
        check=True,
        cwd=work_dir,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        timeout=SCRIPT_TIMEOUT
    )
    return result.stdout, result.stderr

def run_script_with_name(entry, all_current=False, *, log_retry=print):
    """Wrapper function to run script and return the entry for tracking.
    Retry failures other than timeouts and confirmed site unavailability."""
    last_stdout, last_stderr, last_failure_type = "", "", None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            stdout, stderr = run_script(entry, all_current)
            return entry, True, stdout, stderr, None
        except subprocess.TimeoutExpired:
            error_msg = f"Script timed out after {SCRIPT_TIMEOUT} seconds"
            return entry, False, "", error_msg, "timeout"
        except subprocess.CalledProcessError as e:
            last_stdout = e.stdout or ""
            last_stderr = e.stderr or str(e)
            if e.returncode == BOARD_UNAVAILABLE_EXIT_CODE:
                return entry, False, last_stdout, last_stderr, "unavailable"
            last_failure_type = "error"
        except Exception as e:
            last_stdout = ""
            last_stderr = str(e)
            last_failure_type = "error"
        if attempt < MAX_RETRIES:
            delay = 2 ** attempt
            log_retry(f"[RETRY] {entry.name} - Attempt {attempt}/{MAX_RETRIES} failed, retrying in {delay}s...")
            sleep(delay)
    return entry, False, last_stdout, last_stderr, last_failure_type

def read_output_file(filepath):
    print(f"[INFO] Reading output file: {filepath}")
    try:
        return filepath.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"[WARN] Output file not found: {filepath}")
        return None

def parse_job_line(line):
    # Try to split line into title and link (format: Title : link)
    match = re.match(r"(.+?)\s*:\s*(https?://\S+)", line)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return line.strip(), ''

def make_html_table(jobs):
    rows = ['<tr><th>Job Title</th><th>Job Link</th></tr>']
    for title, link in jobs:
        title = escape(title)
        link = escape(link)
        link_html = f'<a href="{link}" target="_blank" rel="noopener">{link}</a>'
        rows.append(f'<tr><td>{title}</td><td>{link_html}</td></tr>')
    return '<table border="1" cellspacing="0" cellpadding="4">' + ''.join(rows) + '</table>'


def make_status_table(heading, companies, status_class, total_collectors):
    if not companies:
        return ""
    heading = f"{heading} ({len(companies)}/{total_collectors})"
    rows = [f'<tr><th scope="col">{escape(heading)}</th></tr>']
    rows.extend(f'<tr><td>{escape(company)}</td></tr>' for company in companies)
    return f'<table class="report-status {status_class}">' + ''.join(rows) + '</table>'

def read_style_block():
    if not os.path.exists(STYLE_PATH):
        print(f"[WARN] Style file not found: {STYLE_PATH}")
        return ""
    with open(STYLE_PATH, "r", encoding="utf-8") as f:
        return f.read()

def read_template():
    if not os.path.exists(TEMPLATE_PATH):
        print(f"[WARN] Template file not found: {TEMPLATE_PATH}")
        # fallback to inline template
        return """<!DOCTYPE html>\n<html>\n<head>\n    <title>Job Hunt Results</title>\n    {style_block}\n</head>\n<body>\n    <h1>Job Hunt Results</h1>\n    {content}\n</body>\n</html>\n"""
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        return f.read()

def archive_old_html():
    if os.path.exists(HTML_OUTPUT):
        # Get last modified time
        mtime = os.path.getmtime(HTML_OUTPUT)
        timestamp = datetime.fromtimestamp(mtime).strftime('%Y%m%d_%H%M%S')
        archive_name = f"jobhunt_results_{timestamp}.html"
        archive_path = os.path.join(ARCHIVE_DIR, archive_name)
        os.makedirs(ARCHIVE_DIR, exist_ok=True)
        print(f"[INFO] Archiving old HTML to {archive_path}")
        shutil.move(HTML_OUTPUT, archive_path)


def find_chrome():
    if sys.platform == "win32":
        import winreg

        key_path = r"Software\Microsoft\Windows\CurrentVersion\App Paths\chrome.exe"
        for hive in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    chrome = Path(winreg.QueryValue(key, None))
                    if chrome.is_file():
                        return str(chrome)
            except OSError:
                continue
        for variable in ("LOCALAPPDATA", "ProgramFiles", "ProgramFiles(x86)"):
            folder = os.environ.get(variable)
            if folder:
                chrome = Path(folder, "Google", "Chrome", "Application", "chrome.exe")
                if chrome.is_file():
                    return str(chrome)
        return shutil.which("chrome.exe")

    if sys.platform == "darwin":
        chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
        if chrome.is_file():
            return str(chrome)
    return shutil.which("google-chrome") or shutil.which("google-chrome-stable")


def open_report_in_chrome(report):
    chrome = find_chrome()
    if not chrome:
        print(f"[WARN] Google Chrome could not be found. Report saved to {report}.")
        return
    args = [chrome]
    profile = os.environ.get("JOBHUNT_CHROME_PROFILE")
    if profile:
        args.append(f"--profile-directory={profile}")
    args.append(Path(report).resolve().as_uri())
    try:
        subprocess.Popen(args)
    except OSError as error:
        print(f"[WARN] Could not open the report in Google Chrome: {error}")


def format_progress_bar(completed, total, bar_length=40):
    fraction = completed / total
    filled = int(bar_length * fraction)
    bar = "█" * filled + "░" * (bar_length - filled)
    return f"[PROGRESS] |{bar}| {completed}/{total} ({fraction:.0%})"


def write_report(successful_collectors, *, unavailable_collectors=(), archive_previous=True):
    html_sections = []
    no_new_jobs = []
    errored = []
    for entry in SCRIPTS:
        name = entry.name
        if name not in successful_collectors:
            errored.append(f"{name} (site unavailable)" if name in unavailable_collectors else name)
            continue

        output = read_output_file(collector_dir(entry) / entry.output)
        if output is None:
            errored.append(name)
            continue

        jobs = []
        for line in output.splitlines():
            title, link = parse_job_line(line)
            if link:
                jobs.append((title, link))
        if jobs:
            html_sections.append(f"<h2>{escape(name)}</h2>\n{make_html_table(jobs)}")
        else:
            no_new_jobs.append(name)

    total_collectors = len(SCRIPTS)
    html_sections.append(make_status_table("Errored out", errored, "errored", total_collectors))
    html_sections.append(make_status_table("No new jobs found", no_new_jobs, "no-jobs", total_collectors))

    html_content = read_template().format(
        style_block=read_style_block(), content="".join(html_sections)
    )
    if archive_previous:
        archive_old_html()
    output_file = Path(HTML_OUTPUT)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(html_content, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all-current", action="store_true", help="include previously seen postings")
    args = parser.parse_args()
    print("[INFO] Starting job scripts and HTML generation...")
    total = len(SCRIPTS)
    workers = min(total, MAX_CONCURRENT_COLLECTORS)
    print(f"[INFO] Running {total} collectors with up to {workers} in parallel "
          f"({SCRIPT_TIMEOUT}s per attempt, up to {MAX_RETRIES} attempts each).")
    interactive = sys.stdout.isatty()
    progress_lock = threading.Lock()
    bar = ""
    if interactive:
        columns = shutil.get_terminal_size().columns
        label_width = len(f"[PROGRESS] || {total}/{total} (100%)")
        bar_length = max(0, min(40, columns - label_width - 1))
        bar = format_progress_bar(0, total, bar_length)
        print(bar, end="", flush=True)

    def log_status(message):
        with progress_lock:
            if interactive:
                print(f"\r{' ' * len(bar)}\r{message}\n{bar}", end="", flush=True)
            else:
                print(message, flush=True)

    def run_timed(entry):
        start = monotonic()
        result = run_script_with_name(entry, args.all_current, log_retry=log_status)
        return (*result, monotonic() - start)

    results = []
    successful_collectors = set()
    unavailable_collectors = set()
    with ThreadPoolExecutor(max_workers=workers) as executor:
        pending = {executor.submit(run_timed, entry): entry for entry in SCRIPTS}

        for completed, future in enumerate(as_completed(pending), start=1):
            del pending[future]
            entry, success, stdout, stderr, failure_type, elapsed = future.result()
            results.append((entry, success, stdout, stderr, failure_type, elapsed))

            if success:
                successful_collectors.add(entry.name)
                status = f"[SUCCESS] Completed {entry.name}"
            elif failure_type == "unavailable":
                unavailable_collectors.add(entry.name)
                status = f"[UNAVAILABLE] {entry.name} - {stderr.strip()}"
            elif failure_type == "timeout":
                status = f"[TIMEOUT] {entry.name} - Script exceeded {SCRIPT_TIMEOUT} seconds"
            else:
                status = f"[ERROR] {entry.name} - Script failed after {MAX_RETRIES} attempt(s)"

            if interactive:
                if not success:
                    log_status(status)
                with progress_lock:
                    waiting = f" | Waiting for {next(iter(pending.values())).name}" if len(pending) == 1 else ""
                    width = max(0, min(bar_length, columns - label_width - len(waiting) - 1))
                    updated = (format_progress_bar(completed, total, width) + waiting)[:columns - 1]
                    print(f"\r{updated.ljust(len(bar))}", end="\n" if completed == total else "", flush=True)
                    bar = updated
            else:
                log_status(f"[PROGRESS] {completed}/{total} {status}")

    print("\n" + "="*80)
    print("DETAILED OUTPUT FROM EACH SCRIPT:")
    print("="*80 + "\n")
    
    # Print outputs sequentially after all scripts complete
    for entry, success, stdout, stderr, failure_type, elapsed in results:
        print(f"\n{'='*80}")
        print(f"OUTPUT FROM: {entry.name} ({entry.source})")
        print(f"STATUS: {'SUCCESS' if success else 'FAILED (' + (failure_type or 'unknown') + ')'} [{elapsed:.1f}s]")
        print(f"{'='*80}")
        if stdout:
            print(stdout)
        if stderr:
            print(f"[STDERR]\n{stderr}")
        print(f"{'='*80}\n")
    
    print("[INFO] All scripts completed. Generating HTML...")
    write_report(successful_collectors, unavailable_collectors=unavailable_collectors)

    # Summary
    total = len(SCRIPTS)
    successful = len(successful_collectors)
    failed = total - successful
    time = datetime.now()
    print(f"\n{'='*80}")
    print(f"SUMMARY: {successful}/{total} scripts completed successfully at {time}")
    last_entry, *_, last_elapsed = results[-1]
    print(f"[INFO] Last collector to finish: {last_entry.name} ({last_elapsed:.1f}s).")
    if failed > 0:
        print(f"WARNING: {failed} collector(s) could not be checked. See their status in the report.")
    print(f"{'='*80}\n")
    
    print(f"[INFO] Results written to {HTML_OUTPUT}")
    open_report_in_chrome(HTML_OUTPUT)

if __name__ == "__main__":
    main()
