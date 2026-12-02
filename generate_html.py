import subprocess
import os
import re
import sys
import shutil
import threading
from pathlib import Path
from datetime import datetime
from html import escape
from concurrent.futures import ThreadPoolExecutor, as_completed

# List of scripts to run and their output files
SCRIPTS = [
    {"script": "src/oracle/oracle_jobs.py", "output": "src/oracle/oracle_last_results.txt", "name": "Oracle"},
    {"script": "src/intel/intel_folsom_jobs.py", "output": "src/intel/intel_folsom_last_results.txt", "name": "Intel"},
    {"script": "src/airbnb/airbnb_jobs.py", "output": "src/airbnb/airbnb_last_results.txt", "name": "Airbnb"},
    {"script": "src/amd/amd_jobs.py", "output": "src/amd/amd_last_results.txt", "name": "AMD"},
    {"script": "src/apple/apple_jobs.py", "output": "src/apple/apple_jobs_last_results.txt", "name": "Apple"},
    {"script": "src/facebook/facebook_jobs.py", "output": "src/facebook/facebook_last_results.txt", "name": "Facebook"},
    {"script": "src/atlassian/atlassian_jobs.py", "output": "src/atlassian/atlassian_last_results.txt", "name": "Atlassian"},
    {"script": "src/crowdstrike/crowdstrike_jobs.py", "output": "src/crowdstrike/crowdstrike_jobs_last_results.txt", "name": "CrowdStrike"},
    {"script": "src/nvidia/nvidia_jobs.py", "output": "src/nvidia/nvidia_jobs_last_results.txt", "name": "Nvidia"},
    {"script": "src/hubspot/hubspot_jobs.py", "output": "src/hubspot/hubspot_last_results.txt", "name": "HubSpot"},
    {"script": "src/doordash/doordash_california_jobs.py", "output": "src/doordash/doordash_california_last_results.txt", "name": "DoorDash"},
    {"script": "src/snowflake/snowflake_california_jobs.py", "output": "src/snowflake/snowflake_california_last_results.txt", "name": "Snowflake"},
    {"script": "src/lyft/lyft_california_jobs.py", "output": "src/lyft/lyft_california_last_results.txt", "name": "Lyft"},
    {"script": "src/uber/uber_california_jobs.py", "output": "src/uber/uber_california_last_results.txt", "name": "Uber"},
    {"script": "src/databricks/databricks_california_jobs.py", "output": "src/databricks/databricks_california_last_results.txt", "name": "Databricks"},
    {"script": "src/paloalto/paloalto_california_jobs.py", "output": "src/paloalto/paloalto_california_last_results.txt", "name": "Palo Alto Networks"},
    {"script": "src/stripe/stripe_california_jobs.py", "output": "src/stripe/stripe_california_last_results.txt", "name": "Stripe"},
    {"script": "src/rubrik/rubrik_california_jobs.py", "output": "src/rubrik/rubrik_california_last_results.txt", "name": "Rubrik"},
    {"script": "src/salesforce/salesforce_california_jobs.py", "output": "src/salesforce/salesforce_california_jobs_last_results.txt", "name": "Salesforce"},
    {"script": "src/palantir/palantir_california_jobs.py", "output": "src/palantir/palantir_california_last_results.txt", "name": "Palantir"},
]

SCRIPTS += [
    {
        "script": "src/engineering_jobs.py",
        "board": board,
        "output": f"{board}_engineering_last_results.txt",
        "name": name,
    }
    for board, name in (
        ("f5", "F5"),
        ("openai", "OpenAI"),
        ("coreweave", "CoreWeave"),
        ("crusoe", "Crusoe"),
        ("temporal", "Temporal"),
        ("grafana", "Grafana Labs"),
        ("flexe", "Flexe"),
        ("springhealth", "Spring Health"),
        ("tmobile", "T-Mobile"),
        ("expedia", "Expedia Group"),
        ("gitlab", "GitLab"),
        ("microsoft", "Microsoft"),
    )
]

STYLE_PATH = "static/style.css"
TEMPLATE_PATH = "templates/jobhunt_template.html"
OUTPUT_DIR = "output/"
HTML_OUTPUT = OUTPUT_DIR + "jobhunt_results.html"
ARCHIVE_DIR = OUTPUT_DIR + "archives"
COLLECTOR_DIR = Path(OUTPUT_DIR, "washington", "collectors")
SCRIPT_TIMEOUT = 120  # 2 minutes in seconds
MAX_RETRIES = 3  # Total attempts for non-timeout failures

def collector_dir(script_path, board=None):
    return COLLECTOR_DIR / (board or Path(script_path).parent.name)


def run_script(script_path, board=None):
    """Run script and capture output"""
    work_dir = collector_dir(script_path, board)
    work_dir.mkdir(parents=True, exist_ok=True)
    command = [sys.executable, str(Path(script_path).resolve())]
    if board:
        command.append(board)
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

def run_script_with_name(entry):
    """Wrapper function to run script and return the entry for tracking.
    Retries up to MAX_RETRIES times for non-timeout failures."""
    last_stdout, last_stderr, last_failure_type = "", "", None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            stdout, stderr = run_script(entry["script"], entry.get("board"))
            return entry, True, stdout, stderr, None
        except subprocess.TimeoutExpired:
            error_msg = f"Script timed out after {SCRIPT_TIMEOUT} seconds"
            return entry, False, "", error_msg, "timeout"
        except subprocess.CalledProcessError as e:
            last_stdout = e.stdout or ""
            last_stderr = e.stderr or str(e)
            last_failure_type = "error"
        except Exception as e:
            last_stdout = ""
            last_stderr = str(e)
            last_failure_type = "error"
        if attempt < MAX_RETRIES:
            print(f"[RETRY] {entry['name']} - Attempt {attempt}/{MAX_RETRIES} failed, retrying...")
    return entry, False, last_stdout, last_stderr, last_failure_type

def read_output_file(filepath):
    print(f"[INFO] Reading output file: {filepath}")
    if not os.path.exists(filepath):
        print(f"[WARN] Output file not found: {filepath}")
        return "No output file found."
    with open(filepath, "r", encoding="utf-8") as f:
        return f.read()

def parse_job_line(line):
    # Try to split line into title and link (format: Title : link)
    match = re.match(r"(.+?)\s*:\s*(https?://\S+)", line)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return line.strip(), ''

def make_html_table(lines):
    rows = []
    for line in lines:
        title, link = parse_job_line(line)
        title = escape(title)
        if link:
            link = escape(link)
            link_html = f'<a href="{link}" target="_blank" rel="noopener">{link}</a>'
        else:
            link_html = ''
        # If no new jobs found, just show the message spanning both columns
        if title.lower().startswith('no new jobs'):
            rows.append(f'<tr><td colspan="2">{title}</td></tr>')
        else:
            rows.append(f'<tr><td>{title}</td><td>{link_html}</td></tr>')
    table = '<table border="1" cellspacing="0" cellpadding="4">'
    table += '<tr><th>Job Title</th><th>Job Link</th></tr>'
    table += ''.join(rows)
    table += '</table>'
    return table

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


def print_progress_bar(completed, total, bar_length=40):
    """Print a progress bar to the console, overwriting the current line."""
    fraction = completed / total
    filled = int(bar_length * fraction)
    bar = '█' * filled + '░' * (bar_length - filled)
    percent = fraction * 100
    sys.stdout.write(f'\r[PROGRESS] |{bar}| {completed}/{total} ({percent:.0f}%)')
    sys.stdout.flush()
    if completed == total:
        sys.stdout.write('\n')


def write_report(successful_collectors, *, archive_previous=True):
    html_sections = []
    for entry in SCRIPTS:
        name = entry["name"]
        if name in successful_collectors:
            work_dir = collector_dir(entry["script"], entry.get("board"))
            output = read_output_file(work_dir / Path(entry["output"]).name)
            lines = [line for line in output.splitlines() if line.strip()]
        else:
            lines = ["The job board could not be checked on this run."]
        html_sections.append(f"<h2>{escape(name)}</h2>\n{make_html_table(lines)}")

    html_content = read_template().format(
        style_block=read_style_block(), content="".join(html_sections)
    )
    if archive_previous:
        archive_old_html()
    output_file = Path(HTML_OUTPUT)
    output_file.parent.mkdir(parents=True, exist_ok=True)
    output_file.write_text(html_content, encoding="utf-8")


def main():
    print("[INFO] Starting job scripts and HTML generation...")
    print(f"[INFO] Running {len(SCRIPTS)} scripts in parallel (timeout: {SCRIPT_TIMEOUT}s each, max retries: {MAX_RETRIES})...")

    total = len(SCRIPTS)
    completed_count = 0
    progress_lock = threading.Lock()

    # Show initial progress bar
    print_progress_bar(0, total)

    # Run all scripts in parallel and collect results
    results = []
    successful_collectors = set()
    with ThreadPoolExecutor(max_workers=total) as executor:
        # Submit all scripts
        futures = {executor.submit(run_script_with_name, entry): entry for entry in SCRIPTS}

        # Wait for all to complete
        for future in as_completed(futures):
            entry, success, stdout, stderr, failure_type = future.result()
            results.append((entry, success, stdout, stderr, failure_type))

            with progress_lock:
                completed_count += 1
                print_progress_bar(completed_count, total)

            if success:
                successful_collectors.add(entry["name"])
                print(f"[SUCCESS] Completed {entry['name']}")
            else:
                if failure_type == "timeout":
                    print(f"[TIMEOUT] {entry['name']} - Script exceeded {SCRIPT_TIMEOUT} seconds")
                else:
                    print(f"[ERROR] {entry['name']} - Script failed after {MAX_RETRIES} attempt(s)")
    
    print("\n" + "="*80)
    print("DETAILED OUTPUT FROM EACH SCRIPT:")
    print("="*80 + "\n")
    
    # Print outputs sequentially after all scripts complete
    for entry, success, stdout, stderr, failure_type in results:
        print(f"\n{'='*80}")
        print(f"OUTPUT FROM: {entry['name']} ({entry['script']})")
        print(f"STATUS: {'SUCCESS' if success else 'FAILED (' + (failure_type or 'unknown') + ')'}")
        print(f"{'='*80}")
        if stdout:
            print(stdout)
        if stderr:
            print(f"[STDERR]\n{stderr}")
        print(f"{'='*80}\n")
    
    print("[INFO] All scripts completed. Generating HTML...")
    write_report(successful_collectors)

    # Summary
    total = len(SCRIPTS)
    successful = len(successful_collectors)
    failed = total - successful
    time = datetime.now()
    print(f"\n{'='*80}")
    print(f"SUMMARY: {successful}/{total} scripts completed successfully at {time}")
    if failed > 0:
        print(f"WARNING: {failed} collector(s) could not be checked. See their status in the report.")
    print(f"{'='*80}\n")
    
    print(f"[INFO] Results written to {HTML_OUTPUT}")
    open_report_in_chrome(HTML_OUTPUT)

if __name__ == "__main__":
    main()
