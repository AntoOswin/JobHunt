"""Single-line, thread-safe progress for concurrent company searches."""

import shutil
import sys
from threading import Lock
from time import monotonic


def progress_line(completed, total, names, columns, elapsed=0):
    """Fit the newest active names and progress within one terminal row."""
    width = max(1, columns - 1)
    fraction = completed / total
    count = f"{completed}/{total} ({fraction:.0%})"
    label = "[PROGRESS] "
    suffix = ""
    if names:
        if completed == total - 1:
            suffix = f" | Waiting for {names[0]} ({elapsed:.0f}s)"
        else:
            for n in range(min(len(names), 3), 0, -1):
                extra = f" +{len(names) - n}" if n < len(names) else ""
                suffix = f" | Running: {', '.join(names[:n])}{extra}"
                if len(label + count + suffix) + 15 <= width:
                    break

    available = width - len(label + count + suffix) - 3
    if available < 4:
        if len(count + suffix) > width and names:
            suffix = f" {names[0]}" + (f" +{len(names) - 1}" if len(names) > 1 else "")
        return (count + suffix)[:width]
    # Reserve room for company names so the bar stays stable as workers change.
    length = min(40, available, max(12, width - 65))
    filled = int(length * fraction)
    bar = "█" * filled + "░" * (length - filled)
    return f"{label}|{bar}| {count}{suffix}"


class Progress:
    def __init__(self, total):
        self.total = total
        self.completed = 0
        self.active = {}
        self.lock = Lock()
        self.interactive = sys.stdout.isatty()
        self.width = 0
        self.last_finished = None

    def start(self, name):
        with self.lock:
            self.active[name] = monotonic()
            self._draw()

    def finish(self, name, success, status):
        with self.lock:
            elapsed = monotonic() - self.active.pop(name)
            self.last_finished = (name, elapsed)
            self.completed += 1
            if self.interactive:
                self._draw("" if success else status)
            else:
                print(f"[PROGRESS] {self.completed}/{self.total} {status}", flush=True)
            return elapsed

    def log(self, message):
        with self.lock:
            if self.interactive:
                self._draw(message)
            else:
                print(message, flush=True)

    def refresh(self):
        with self.lock:
            if self.active and self.completed == self.total - 1:
                self._draw()

    def _draw(self, message=""):
        if not self.interactive:
            return
        columns = shutil.get_terminal_size().columns
        names = list(reversed(self.active))
        elapsed = monotonic() - self.active[names[0]] if names else 0
        line = progress_line(self.completed, self.total, names, columns, elapsed)
        clear = "\r" + " " * min(self.width, columns - 1) + "\r"
        prefix = clear + message + "\n" if message else "\r"
        padding = 0 if message else min(self.width, columns - 1)
        print(prefix + line.ljust(padding), end="\n" if self.completed == self.total else "", flush=True)
        self.width = len(line)
