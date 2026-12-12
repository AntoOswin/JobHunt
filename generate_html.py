import argparse
import subprocess
import os
import re
import sys
import shutil
from pathlib import Path
from datetime import datetime
from html import escape
from time import monotonic, sleep
from concurrent.futures import ThreadPoolExecutor, wait

from src.progress import Progress
from src.career_response import BOARD_UNAVAILABLE_EXIT_CODE
from src.collectors import COLLECTORS, COLLECTOR_DIR, ROOT, write_text


SCRIPTS = tuple(collector for collector in COLLECTORS if collector.enabled)

STYLE_PATH = ROOT / "static/style.css"
TEMPLATE_PATH = ROOT / "templates/jobhunt_template.html"
OUTPUT_DIR = ROOT / "output"
HTML_OUTPUT = OUTPUT_DIR / "jobhunt_results.html"
ARCHIVE_DIR = OUTPUT_DIR / "archives"
MAX_CONCURRENT_COLLECTORS = 8
SCRIPT_TIMEOUT = 120  # 2 minutes in seconds
MAX_RETRIES = 3  # Total attempts for retryable failures


def collector_dir(collector):
    return COLLECTOR_DIR / collector.key


def run_script(collector, all_current=False):
    """Run one collector in its own state directory."""
    command = [sys.executable, "-m", "src.collectors", collector.key,
               "--state-dir", str(collector_dir(collector).resolve())]
    if all_current:
        command.append("--all-current")
    result = subprocess.run(
        command,
        check=True,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
        timeout=SCRIPT_TIMEOUT
    )
    return result.stdout, result.stderr


def run_script_with_name(entry, all_current=False, *, log_retry=print):
    """Retry failures other than timeouts and confirmed site unavailability."""
    last_stdout, last_stderr = "", ""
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
        except Exception as e:
            last_stdout = ""
            last_stderr = str(e)
        if attempt < MAX_RETRIES:
            delay = 2 ** attempt
            log_retry(f"[RETRY] {entry.name} - Attempt {attempt}/{MAX_RETRIES} failed, retrying in {delay}s...")
            sleep(delay)
    return entry, False, last_stdout, last_stderr, "error"


def read_output_file(filepath):
    try:
        return filepath.read_text(encoding="utf-8")
    except FileNotFoundError:
        print(f"[WARN] Output file not found: {filepath}")
        return None


def parse_job_line(line):
    match = re.match(r"(.+?)\s*:\s*(https?://\S+)", line)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return line.strip(), ''


def make_html_table(jobs):
    rows = ['<tr><th scope="col">Job Title</th><th scope="col">Job Link</th></tr>']
    for title, link in jobs:
        title = escape(title)
        link = escape(link)
        link_html = f'<a href="{link}" target="_blank" rel="noopener">{link}</a>'
        rows.append(f'<tr><td>{title}</td><td>{link_html}</td></tr>')
    return '<table>' + ''.join(rows) + '</table>'


def make_status_table(heading, companies, status_class, total_collectors):
    if not companies:
        return ""
    heading = f"{heading} ({len(companies)}/{total_collectors})"
    rows = [f'<tr><th scope="col">{escape(heading)}</th></tr>']
    rows.extend(f'<tr><td>{escape(company)}</td></tr>' for company in companies)
    return f'<table id="{status_class}" class="report-status {status_class}">' + ''.join(rows) + '</table>'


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
        mtime = os.path.getmtime(HTML_OUTPUT)
        timestamp = datetime.fromtimestamp(mtime).strftime('%Y%m%d_%H%M%S')
        archive_name = f"jobhunt_results_{timestamp}.html"
        archive_path = os.path.join(ARCHIVE_DIR, archive_name)
        os.makedirs(ARCHIVE_DIR, exist_ok=True)
        print(f"[INFO] Archiving old HTML to {archive_path}")
        shutil.copy2(HTML_OUTPUT, archive_path)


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


def write_report(successful_collectors, *, unavailable_collectors=(), archive_previous=True, all_current=False):
    html_sections = []
    job_count = 0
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
            job_count += len(jobs)
            html_sections.append(f"<h2>{escape(name)}</h2>\n{make_html_table(jobs)}")
        else:
            no_new_jobs.append(name)

    total_collectors = len(SCRIPTS)
    mode = "All current matches" if all_current else "New matches"
    jobs_label = "job" if job_count == 1 else "jobs"
    employers_label = "employer" if len(html_sections) == 1 else "employers"
    summary = (f"<p>{mode} &middot; {datetime.now():%b %d, %Y at %H:%M}</p>"
               f"<p><strong>{job_count} {jobs_label}</strong> across {len(html_sections)} {employers_label}"
               f" &middot; {total_collectors - len(errored)}/{total_collectors} checked successfully</p>")
    links = []
    if errored:
        links.append(f'<a href="#errored">Errored out ({len(errored)})</a>')
    if no_new_jobs:
        links.append(f'<a href="#no-jobs">No new jobs found ({len(no_new_jobs)})</a>')
    if links:
        summary += '<nav aria-label="Report sections">' + "".join(links) + '</nav>'
    html_sections.append(make_status_table("Errored out", errored, "errored", total_collectors))
    html_sections.append(make_status_table("No new jobs found", no_new_jobs, "no-jobs", total_collectors))

    html_content = read_template().format(
        style_block=read_style_block(), summary=summary, content="".join(html_sections)
    )
    if archive_previous:
        archive_old_html()
    output_file = Path(HTML_OUTPUT)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    write_text(output_file, html_content)


def run_collectors(workers, *, all_current=False, verbose=False):
    progress = Progress(len(SCRIPTS))

    def run_timed(entry):
        progress.start(entry.name)
        _, success, stdout, stderr, failure = run_script_with_name(entry, all_current, log_retry=progress.log)
        if success:
            status = f"[SUCCESS] Completed {entry.name}"
        elif failure == "unavailable":
            status = f"[UNAVAILABLE] {entry.name} - {stderr.strip()}"
        elif failure == "timeout":
            status = f"[TIMEOUT] {entry.name} - Script exceeded {SCRIPT_TIMEOUT} seconds"
        else:
            status = f"[ERROR] {entry.name} - Script failed after {MAX_RETRIES} attempt(s)"
        elapsed = progress.finish(entry.name, success, status)
        return entry.name, success, failure, stdout, stderr, elapsed

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = [executor.submit(run_timed, entry) for entry in SCRIPTS]
        while wait(futures, timeout=1).not_done:
            progress.refresh()

    successful = set()
    unavailable = set()
    for future in futures:
        name, success, failure, stdout, stderr, elapsed = future.result()
        if success:
            successful.add(name)
        elif failure == "unavailable":
            unavailable.add(name)
        if verbose:
            print(f"\n[{failure or 'success'}] {name} ({elapsed:.1f}s)")
            if stdout:
                print(stdout.rstrip())
        else:
            for line in stdout.splitlines():
                if line.startswith("[WARN]"):
                    print(line)
        if stderr and (verbose or failure not in ("unavailable", "timeout")):
            print(f"[{name}] {stderr.strip()}")
    return successful, unavailable, progress.last_finished


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all-current", action="store_true", help="include previously seen postings")
    parser.add_argument("--no-browser", action="store_true", help="save the report without launching Chrome")
    parser.add_argument("--verbose", action="store_true", help="print each collector's output and duration")
    args = parser.parse_args()
    total = len(SCRIPTS)
    if not total:
        parser.error("No collectors enabled")
    workers = min(total, MAX_CONCURRENT_COLLECTORS)
    print(f"[INFO] Running {total} collectors with up to {workers} in parallel "
          f"({SCRIPT_TIMEOUT}s per attempt, up to {MAX_RETRIES} attempts each).")
    started = monotonic()
    successful, unavailable, last = run_collectors(workers, all_current=args.all_current, verbose=args.verbose)
    write_report(successful, unavailable_collectors=unavailable, all_current=args.all_current)

    print(f"\nSUMMARY: {len(successful)}/{total} collectors completed successfully in {monotonic() - started:.1f}s.")
    print(f"[INFO] Last collector to finish: {last[0]} ({last[1]:.1f}s).")
    if len(successful) < total:
        print(f"WARNING: {total - len(successful)} collector(s) could not be checked. See their status in the report.")
    print(f"[INFO] Results written to {HTML_OUTPUT}")
    if not args.no_browser:
        open_report_in_chrome(HTML_OUTPUT)


if __name__ == "__main__":
    main()
