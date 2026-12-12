"""Validated report preferences. The registry owns provider details."""

import json
from dataclasses import dataclass
from pathlib import Path

from src.collectors import BY_KEY, COLLECTORS, ROOT


PROFILES = {"washington": "washington", "california": "california",
            "vikram": "washington", "anto": "california"}


@dataclass(frozen=True)
class Settings:
    profile: str
    entries: tuple
    max_workers: int
    timeout_seconds: int
    max_attempts: int
    open_browser: bool
    chrome_profile: str
    backup_count: int
    root: Path

    @property
    def database(self):
        return self.root / "data" / f"{self.profile}.db"

    @property
    def report(self):
        # Preserve the original report path for existing bookmarks.
        directory = self.root / "output"
        if self.profile != "washington":
            directory /= self.profile
        return directory / "jobhunt_results.html"


def read_config(path):
    def unique(pairs):
        values = dict(pairs)
        if len(values) != len(pairs):
            raise ValueError(f"Duplicate key in {path}")
        return values

    data = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(data, dict):
        raise ValueError(f"Expected a JSON object in {path}")
    return data


def load_settings(profile="washington", only=None, exclude=None, *, root=ROOT):
    profile = PROFILES[profile]
    directory = root / "config"
    config = read_config(directory / f"{profile}.json")
    local = directory / f"{profile}.local.json"
    flags = config.pop("companies", None)
    if not isinstance(flags, dict) or flags.keys() != BY_KEY.keys():
        raise ValueError("companies must contain each registered employer exactly once")
    if local.exists():
        overrides = read_config(local)
        choices = overrides.pop("companies", {})
        if not isinstance(choices, dict) or choices.keys() - flags.keys():
            raise ValueError("Invalid local company settings")
        flags.update(choices)
        config.update(overrides)
    limits = {"max_workers": 64, "max_attempts": 10, "timeout_seconds": 3600, "backup_count": 100}
    if config.keys() != limits.keys() | {"chrome_profile", "open_browser"}:
        raise ValueError("Missing or unknown profile settings")
    for key, maximum in limits.items():
        if type(config[key]) is not int or not 1 <= config[key] <= maximum:
            raise ValueError(f"{key} must be an integer between 1 and {maximum}")
    if not isinstance(config["chrome_profile"], str) or not isinstance(config["open_browser"], bool):
        raise ValueError("Invalid Chrome settings")
    if not all(isinstance(v, bool) for v in flags.values()):
        raise ValueError("Company switches must be true or false")

    def keys(value):
        selected = {k.strip().lower() for k in value.split(",")}
        unknown = selected - flags.keys()
        if unknown:
            raise ValueError(f"Unknown employer keys: {sorted(unknown)}")
        return selected

    enabled = keys(only) if only is not None else {k for k, v in flags.items() if v}
    if exclude is not None:
        enabled -= keys(exclude)
    if not enabled:
        raise ValueError("No employers selected")
    entries = tuple(entry for entry in COLLECTORS if entry.key in enabled)
    return Settings(profile, entries, root=root, **config)
