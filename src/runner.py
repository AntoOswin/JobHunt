"""Bounded, independently timed live searches. Only the parent publishes results."""

from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass
import json
import os
import subprocess
import sys
from time import sleep

from src.career_response import BOARD_UNAVAILABLE_EXIT_CODE
from src.collectors import ROOT
from src.job_postings import Job
from src.progress import Progress


@dataclass
class Result:
    jobs: list
    failure: str = ""
    message: str = ""
    elapsed: float = 0


def run_board(entry, settings, log):
    command = [sys.executable, "-m", "src.collectors", entry.key, "--profile", settings.profile]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    for attempt in range(1, settings.max_attempts + 1):
        try:
            result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True,
                                    encoding="utf-8", env=env, timeout=settings.timeout_seconds)
            if result.returncode == BOARD_UNAVAILABLE_EXIT_CODE:
                return Result([], "unavailable", result.stderr.strip())
            if result.returncode:
                raise ValueError(result.stderr.strip() or f"Exit code {result.returncode}")
            rows = json.loads(result.stdout)
            if not isinstance(rows, list):
                raise ValueError("Expected a list of postings")
            return Result([Job(**row) for row in rows], message=result.stderr.strip())
        except subprocess.TimeoutExpired:
            return Result([], "timeout", f"Exceeded {settings.timeout_seconds}s")
        except (ValueError, TypeError, OSError) as error:
            if attempt == settings.max_attempts:
                return Result([], "error", str(error))
            delay = 2 ** attempt
            reason = str(error).strip().splitlines()[-1] if str(error).strip() else type(error).__name__
            log(f"[RETRY] {entry.name} - Attempt {attempt}/{settings.max_attempts} failed "
                f"({reason}), retrying in {delay}s")
            sleep(delay)


def run_collectors(settings, ordered, verbose=False):
    progress = Progress(len(ordered))

    def run_timed(entry):
        progress.start(entry.name)
        result = run_board(entry, settings, progress.log)
        if result.failure:
            detail = result.message.splitlines()[-1] if result.message else "No details"
            status = f"[{result.failure.upper()}] {entry.name} - {detail}"
        else:
            status = f"[SUCCESS] Completed {entry.name}"
        result.elapsed = progress.finish(entry.name, not result.failure, status)
        return result

    with ThreadPoolExecutor(max_workers=min(settings.max_workers, len(ordered))) as executor:
        futures = {entry.key: executor.submit(run_timed, entry) for entry in ordered}
        while wait(futures.values(), timeout=1).not_done:
            progress.refresh()

    results = {key: future.result() for key, future in futures.items()}
    for entry in settings.entries:
        result = results[entry.key]
        if verbose:
            print(f"{entry.name} ({result.elapsed:.1f}s) - {len(result.jobs)} matches")
        if verbose and result.message:
            print(result.message)
        elif not result.failure:
            for line in result.message.splitlines():
                if line.startswith("[WARN]"):
                    print(line)
    name, duration = progress.last_finished
    print(f"[INFO] Last collector to finish: {name} ({duration:.1f}s).")
    return results
