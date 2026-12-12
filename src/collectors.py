import argparse
from dataclasses import dataclass
from datetime import datetime
import importlib
import json
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

from src.career_response import CareerBoardUnavailable, BOARD_UNAVAILABLE_EXIT_CODE
from src.job_postings import is_relevant_role, matches_locations


ROOT = Path(__file__).resolve().parents[1]
COLLECTOR_DIR = ROOT / "output" / "washington" / "collectors"


@dataclass(frozen=True)
class Collector:
    key: str
    name: str
    source: str
    output: str
    history: str
    args: tuple = ()
    enabled: bool = True

    def adapter(self):
        module, _, function = self.source.partition(":")
        return getattr(importlib.import_module(f"src.{module}"), function or "collect_jobs")


# Existing state filenames are part of the on-disk format, independent of module names.
def company(key, name, *, stem=None, output=None, enabled=True):
    stem = stem or key
    return Collector(key, name, f"adapters.{key}", output or f"{stem}_last_results.txt",
                     f"{stem}_jobs_visited.json", enabled=enabled)


def shared(key, name, provider, *args, enabled=True):
    source = provider if ":" in provider else f"engineering_jobs:{provider}"
    return Collector(
        key, name, source, f"{key}_engineering_last_results.txt",
        f"{key}_engineering_jobs_visited.json", args, enabled,
    )


def workday(key, name, tenant, host, board, output, history, queries=("",), transport="requests"):
    return Collector(key, name, "engineering_jobs:workday_jobs", output, history, (tenant, host, board, queries, transport))


COLLECTORS = (
    company("oracle", "Oracle"),
    workday("intel", "Intel", "intel", "wd1", "External", "intel_folsom_last_results.txt", "intel_folsom_jobs_visited.json"),
    company("airbnb", "Airbnb"),
    company("amd", "AMD"),
    company("apple", "Apple", output="apple_jobs_last_results.txt"),
    company("facebook", "Facebook"),
    company("atlassian", "Atlassian"),
    workday("crowdstrike", "CrowdStrike", "crowdstrike", "wd5", "crowdstrikecareers", "crowdstrike_jobs_last_results.txt", "crowdstrike_jobs_visited.json", transport="chrome"),
    workday("nvidia", "Nvidia", "nvidia", "wd5", "NVIDIAExternalCareerSite", "nvidia_jobs_last_results.txt", "nvidia_jobs_visited.json", transport="chrome"),
    company("hubspot", "HubSpot"),
    Collector("doordash", "DoorDash", "engineering_jobs:greenhouse_jobs", "doordash_california_last_results.txt", "doordash_california_jobs_visited.json", ("doordashusa", "internal_job_id")),
    Collector("snowflake", "Snowflake", "engineering_jobs:ashby_jobs", "snowflake_california_last_results.txt", "snowflake_california_jobs_visited.json", ("snowflake",)),
    Collector("lyft", "Lyft", "engineering_jobs:greenhouse_jobs", "lyft_california_last_results.txt", "lyft_california_jobs_visited.json", ("lyft",)),
    company("uber", "Uber", stem="uber_california"),
    Collector("databricks", "Databricks", "engineering_jobs:greenhouse_jobs", "databricks_california_last_results.txt", "databricks_california_jobs_visited.json", ("databricks", "internal_job_id")),
    company("paloalto", "Palo Alto Networks", stem="paloalto_california"),
    company("stripe", "Stripe", stem="stripe_california"),
    Collector("rubrik", "Rubrik", "engineering_jobs:greenhouse_jobs", "rubrik_california_last_results.txt", "rubrik_california_jobs_visited.json", ("rubrik",), enabled=False),
    workday("salesforce", "Salesforce", "salesforce", "wd12", "External_Career_Site", "salesforce_california_jobs_last_results.txt", "salesforce_california_jobs_visited.json"),
    company("palantir", "Palantir", stem="palantir_california"),
    shared("f5", "F5", "workday_jobs", "ffive", "wd5", "f5jobs", ("", "software")),
    shared("openai", "OpenAI", "ashby_jobs", "openai"),
    shared("coreweave", "CoreWeave", "greenhouse_jobs", "coreweave"),
    shared("crusoe", "Crusoe", "ashby_jobs", "crusoe"),
    shared("temporal", "Temporal", "ashby_jobs", "temporal"),
    shared("grafana", "Grafana Labs", "greenhouse_jobs", "grafanalabs"),
    shared("flexe", "Flexe", "greenhouse_jobs", "flexe"),
    shared("springhealth", "Spring Health", "ashby_jobs", "deaa6ad2-d184-436b-b69e-17f761da1d94"),
    shared("tmobile", "T-Mobile", "workday_jobs", "tmobile", "wd1", "External", ("", "software")),
    shared("expedia", "Expedia Group", "workday_jobs", "expedia", "wd108", "search", ("", "software")),
    shared("gitlab", "GitLab", "greenhouse_jobs", "gitlab"),
    shared("anthropic", "Anthropic", "greenhouse_jobs", "anthropic"),
    shared("chainguard", "Chainguard", "greenhouse_jobs", "chainguard"),
    shared("clickhouse", "ClickHouse", "ashby_jobs", "clickhouse"),
    shared("docker", "Docker", "ashby_jobs", "docker"),
    shared("mongodb", "MongoDB", "greenhouse_jobs", "mongodb"),
    shared("okta", "Okta", "greenhouse_jobs", "okta"),
    shared("reddit", "Reddit", "greenhouse_jobs", "reddit"),
    shared("robinhood", "Robinhood", "greenhouse_jobs", "robinhood"),
    shared("supabase", "Supabase", "ashby_jobs", "supabase"),
    shared("tailscale", "Tailscale", "greenhouse_jobs", "tailscale"),
    shared("adobe", "Adobe", "workday_jobs", "adobe", "wd5", "external_experienced"),
    shared("block", "Block", "greenhouse_jobs", "block"),
    shared("cisco", "Cisco", "workday_jobs", "cisco", "wd5", "Cisco_Careers"),
    company("google", "Google"),
    shared("remitly", "Remitly", "workday_jobs", "remitly", "wd5", "Remitly_Careers"),
    shared("smartsheet", "Smartsheet", "greenhouse_jobs", "smartsheet"),
    company("snap", "Snap"),
    shared("thetradedesk", "The Trade Desk", "greenhouse_jobs", "thetradedesk"),
    shared("zillow", "Zillow", "workday_jobs", "zillow", "wd5", "zillow_group_external"),
    shared("zoom", "Zoom", "workday_jobs", "zoom", "wd5", "Zoom"),
    company("hpe", "HPE / Juniper", enabled=False),
    company("redhat", "Red Hat"),
    company("servicenow", "ServiceNow"),
    company("walmart", "Walmart Global Tech"),
    shared("bytedance", "ByteDance", "career_site_jobs:bytedance_jobs"),
    shared("plaid", "Plaid", "ashby_jobs", "plaid", True),
    shared("brex", "Brex", "greenhouse_jobs", "brex", None, True),
    shared("axon", "Axon", "greenhouse_jobs", "axon", None, True),
    shared("costco", "Costco IT", "career_site_jobs:taleo_jobs", "COSTCO", 51),
    shared("disney", "Disney / ESPN", "career_site_jobs:disney_jobs"),
    shared("finvari", "Finvari", "ashby_jobs", "finvari", True),
    shared("render", "Render", "ashby_jobs", "render", True),
    shared("coinbase", "Coinbase", "greenhouse_jobs", "coinbase", None, True),
    shared("akamai", "Akamai", "career_site_jobs:oracle_ce_jobs", "https://fa-extu-saasfaprod1.fa.ocs.oraclecloud.com", "CX_1"),
    shared("twilio", "Twilio", "greenhouse_jobs", "twilio", None, True),
    shared("elastic", "Elastic", "greenhouse_jobs", "elastic", None, True),
    shared("deloitte", "Deloitte", "adapters.deloitte:collect_jobs"),
    shared("ukg", "UKG", "career_site_jobs:ukg_jobs"),
    shared("amperity", "Amperity", "greenhouse_jobs", "amperity", None, True),
    shared("gusto", "Gusto", "greenhouse_jobs", "gusto", None, True),
    shared("vercel", "Vercel", "greenhouse_jobs", "vercel", None, True),
    shared("datagrail", "DataGrail", "greenhouse_jobs", "datagrail", None, True),
    shared("engine", "Engine", "greenhouse_jobs", "engine", None, True),
    # Vikram currently works at Microsoft.
    shared("microsoft", "Microsoft", "adapters.microsoft:collect_jobs", enabled=False),
)
BY_KEY = {collector.key: collector for collector in COLLECTORS}


def write_text(path, content):
    path = Path(path)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
        stream.write(content)
    try:
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def read_history(path):
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if isinstance(data, list):
        return dict.fromkeys(map(str, data), {})
    if not isinstance(data, dict):
        raise ValueError(f"Expected a list or object in {path}")
    return data


def collect(collector, all_current=False, *, state_dir=None):
    adapter = collector.adapter()
    directory = state_dir if state_dir is not None else COLLECTOR_DIR / collector.key
    directory.mkdir(parents=True, exist_ok=True)
    history_path = directory / collector.history
    history = read_history(history_path)
    jobs = {}
    for job in adapter(*collector.args):
        if not job.id or not job.title or not job.url.startswith(("https://", "http://")):
            continue
        if is_relevant_role(job.title) and (job.scope or matches_locations(*job.locations)):
            jobs.setdefault(str(job.id), job)

    now = datetime.now().isoformat()
    lines = []
    for job_id, job in jobs.items():
        seen_id = next((key for key in (job_id, *job.previous_ids) if key in history), None)
        if all_current or seen_id is None:
            label = f" [{job.scope}]" if job.scope else ""
            lines.append(f"{' '.join(job.title.split())}{label} : {job.url}")
        history.setdefault(job_id, history[seen_id] if seen_id is not None else {"visited": now})
    write_text(directory / collector.output, "\n".join(lines) or "No new jobs found.")
    write_text(history_path, json.dumps(history, indent=2))
    print(f"{collector.name}: {len(lines)} displayed from {len(jobs)} matching postings")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", choices=BY_KEY)
    parser.add_argument("--state-dir", type=Path, help="override this board's history and result directory")
    parser.add_argument("--all-current", action="store_true", help="include previously seen postings")
    args = parser.parse_args()
    try:
        collect(BY_KEY[args.board], args.all_current, state_dir=args.state_dir)
    except CareerBoardUnavailable as error:
        print(error, file=sys.stderr)
        raise SystemExit(BOARD_UNAVAILABLE_EXIT_CODE) from None


if __name__ == "__main__":
    main()
