"""A lightweight, dependency-free console progress bar."""

from __future__ import annotations

import shutil
import sys
import time
from typing import Callable

# Progress callback: (done, section_label, filename).
ProgressFn = Callable[[int, str, str], None]


class ProgressBar:
    """Console progress bar that writes to stderr.

    On a TTY it redraws a single line in place; when output is redirected it
    prints periodic newline updates so logs stay readable.
    """

    def __init__(self, total: int, width: int = 28, stream=sys.stderr) -> None:
        self.total = max(int(total), 1)
        self.width = width
        self.stream = stream
        self.tty = bool(getattr(stream, "isatty", lambda: False)())
        self.start = time.time()
        self._last_emit = 0.0

    @staticmethod
    def _fmt_eta(seconds: float) -> str:
        seconds = int(max(seconds, 0))
        h, rem = divmod(seconds, 3600)
        m, s = divmod(rem, 60)
        if h:
            return f"{h:d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def update(self, done: int, detail: str = "") -> None:
        frac = min(done / self.total, 1.0)
        elapsed = time.time() - self.start
        rate = done / elapsed if elapsed > 0 else 0.0
        eta = (self.total - done) / rate if rate > 0 else 0.0

        filled = int(self.width * frac)
        bar = "#" * filled + "-" * (self.width - filled)
        head = (f"[{bar}] {frac * 100:5.1f}%  {done}/{self.total}  "
                f"ETA {self._fmt_eta(eta)}")

        if self.tty:
            cols = shutil.get_terminal_size((100, 20)).columns
            line = f"{head}  {detail}" if detail else head
            self.stream.write("\r" + line[: cols - 1] + "\033[K")
            self.stream.flush()
        else:
            now = time.time()
            step = max(1, self.total // 20)
            if done == self.total or done % step == 0 or now - self._last_emit > 5:
                self._last_emit = now
                self.stream.write(f"{head}  {detail}\n")
                self.stream.flush()

    def finish(self) -> None:
        if self.tty:
            self.stream.write("\n")
            self.stream.flush()
