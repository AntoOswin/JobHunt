"""Build and atomically publish one profile's HTML report."""

from datetime import datetime
from html import escape
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import NamedTemporaryFile

from src.collectors import ROOT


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


def render(settings, results, all_current):
    sections, empty, errors = [], [], []
    jobs_count = 0
    for entry in settings.entries:
        result = results[entry.key]
        if result.failure:
            detail = " (site unavailable)" if result.failure == "unavailable" else ""
            errors.append(entry.name + detail)
        elif result.jobs:
            jobs = [(job.title + (f" [{job.scope}]" if job.scope else ""), job.url) for job in result.jobs]
            jobs_count += len(jobs)
            sections.append(f"<h2>{escape(entry.name)}</h2>\n{make_html_table(jobs)}")
        else:
            empty.append(entry.name)

    total = len(settings.entries)
    mode = "All current matches" if all_current else "New matches"
    summary = (f"<p>{mode} &middot; {datetime.now():%b %d, %Y at %H:%M}</p>"
               f"<p><strong>{jobs_count} job{'s' if jobs_count != 1 else ''}</strong> across "
               f"{len(sections)} employer{'s' if len(sections) != 1 else ''}"
               f" &middot; {total - len(errors)}/{total} checked successfully</p>")
    links = []
    for title, companies, anchor in (("Errored out", errors, "errored"), ("No new jobs found", empty, "no-jobs")):
        if companies:
            links.append(f'<a href="#{anchor}">{title} ({len(companies)})</a>')
            sections.append(make_status_table(title, companies, anchor, total))
    if links:
        summary += '<nav aria-label="Report sections">' + "".join(links) + '</nav>'
    template = (ROOT / "templates/jobhunt_template.html").read_text(encoding="utf-8")
    return template.format(
        region=settings.profile.title(),
        exception=" &middot; Oracle nationwide" if "oracle" in results else "",
        style_block=(ROOT / "static/style.css").read_text(encoding="utf-8"),
        summary=summary, content="".join(sections),
    )


def publish(destination, html):
    destination.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=destination.parent, delete=False) as handle:
        temp = Path(handle.name)
    try:
        temp.write_text(html, encoding="utf-8")
        if destination.exists():
            archives = destination.parent / "archives"
            archives.mkdir(exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
            shutil.copy2(destination, archives / f"jobhunt_results_{stamp}.html")
        temp.replace(destination)
    finally:
        temp.unlink(missing_ok=True)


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


def open_report_in_chrome(report, profile=''):
    chrome = find_chrome()
    if not chrome:
        print(f"[WARN] Google Chrome could not be found. Report saved to {report}.")
        return
    args = [chrome]
    profile = profile or os.environ.get("JOBHUNT_CHROME_PROFILE")
    if profile:
        args.append(f"--profile-directory={profile}")
    args.append(Path(report).resolve().as_uri())
    try:
        subprocess.Popen(args)
    except OSError as error:
        print(f"[WARN] Could not open the report in Google Chrome: {error}")
