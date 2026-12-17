"""Build two independent unpacked Chrome extensions from the shared form code."""
import json
from pathlib import Path
from shutil import copyfile

TOOLS = Path(__file__).resolve().parent
COMMON = TOOLS / "workday-apply-helper"
SOURCE = TOOLS / "form-helpers"
OUTPUT = TOOLS / "generated"
GREENHOUSE = [
    f"https://{name}.{region}greenhouse.io/*"
    for name in ("boards", "job-boards")
    for region in ("", "eu.")
]
CANDIDATE = [
    "https://*.oraclecloud.com/hcmUI/CandidateExperience/*",
    "https://jobs.uber.com/*",
    "https://careers.uber.com/*",
    "https://www.uber.com/*/careers/*",
]
EXCLUDE = ["https://eeho.fa.us2.oraclecloud.com/*", "https://careers.oracle.com/*"]


def build(kind, matches):
    folder = OUTPUT / f"{kind}-apply-helper"
    folder.mkdir(exist_ok=True, parents=True)
    for name in ["fields.js", "learning.js", "library.js", "options.css", "options.js"]:
        copyfile(COMMON / name, folder / name)
    for name in ["flow.js", "background.js"]:
        copyfile(SOURCE / name, folder / name)
    title = kind.title() + " Apply Helper"
    script = dict(matches=matches, js=["fields.js", "library.js", "learning.js", "flow.js"], all_frames=True, run_at="document_idle")
    if kind == "candidate":
        script["exclude_matches"] = EXCLUDE
    manifest = {
        "manifest_version": 3, "name": title, "version": "1.2.0",
        "description": "Fill missing job application answers from your local profile.",
        "permissions": ["storage"],
        "options_page": "options.html",
        "action": {"default_title": title},
        "background": {"service_worker": "background.js"},
        "content_scripts": [script],
    }
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf8")
    options = (COMMON / "options.html").read_text(encoding="utf8")
    for name in ["job.js", "vault.js"]:
        options = options.replace(f'<script defer src="{name}"></script>\n', "")
    options = options.split('  <form id="login-settings"')[0]
    options = (options.split('    <fieldset id="workflow">')[0] +
               '    <label class="check"><input name="automatic" type="checkbox"> '
               'Auto mode — fill missing fields in open applications</label>\n' +
               options.split("    </fieldset>\n", 1)[1] + "</main>\n</html>\n")
    (folder / "options.html").write_text(options.replace("Workday Apply Helper", title)
                                         .replace("Workday employers", "supported employers"), encoding="utf8")
    print(folder)


if __name__ == "__main__":
    # Keep the original unpacked Oracle install self-contained on a fresh checkout.
    for name in ("fields.js", "learning.js", "library.js"):
        copyfile(COMMON / name, TOOLS / "oracle-apply-helper" / name)
    build("greenhouse", GREENHOUSE)
    build("candidate", CANDIDATE)
