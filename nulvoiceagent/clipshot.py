""""add screenshot" — attach the latest clipboard image to a voice-routed message.

Troy's Print key is a Spectacle region grab that goes to the CLIPBOARD only (no
file is saved), and Klipper can't hand images back over D-Bus. So a tiny
watcher (`bin/nulclipshot-watch`, run by nulvoiceagent-clipshot.service) keeps
every image that hits the clipboard in CLIP_DIR. That way "add screenshot" still
finds the screenshot after he has copied some text since.

Delivery (see dispatch.send): Claude Code turns a bracketed paste that is ONLY an
image path into an "[Image #N]" attachment — a path mixed into text stays plain
text. So the path is pasted on its own first, then the message (verified with a
live Claude Code pane, 2026-11-21).
"""

from __future__ import annotations

import hashlib
import re
import subprocess
import time
from pathlib import Path
from typing import Optional

from . import config

CLIP_DIR = config.CACHE_DIR / "clipshots"
KEEP = 30
SCREENSHOT_DIR = Path.home() / "Pictures" / "Screenshots"

# "add screenshot", "and attach the screenshot", "include my last screen shot",
# "with a screenshot" — anywhere in the message (start, middle or end).
_TRIGGER = re.compile(
    r"[\s,;:.]*\b(?:and\s+|also\s+|then\s+)?(?:please\s+)?"
    r"(?:add|attach|include|with|plus|paste|send)\s+"
    r"(?:in\s+)?(?:a|the|my|that|this)?\s*(?:latest\s+|last\s+|recent\s+|new\s+)?"
    r"screen\s?-?shots?\b[\s,;:.!?]*",
    re.IGNORECASE)


def extract(payload: str) -> tuple[str, bool]:
    """(payload without the screenshot phrase, whether it was asked for)."""
    if not _TRIGGER.search(payload or ""):
        return payload, False
    cleaned = _TRIGGER.sub(" ", payload)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,;:")
    return cleaned, True


def _clipboard_types() -> list[str]:
    try:
        cp = subprocess.run(["wl-paste", "--list-types"], capture_output=True,
                            text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return []
    return cp.stdout.split() if cp.returncode == 0 else []


def save_clipboard_image() -> Optional[Path]:
    """If the clipboard holds an image, store it in CLIP_DIR (deduped against the
    newest stored one) and return its path."""
    if "image/png" not in _clipboard_types():
        return None
    try:
        data = subprocess.run(["wl-paste", "--type", "image/png"],
                              capture_output=True, timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    if not data:
        return None
    CLIP_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha1(data).hexdigest()[:12]
    for old in CLIP_DIR.glob(f"*_{digest}.png"):
        return old                              # same image already kept
    path = CLIP_DIR / f"{time.strftime('%Y%m%d_%H%M%S')}_{digest}.png"
    path.write_bytes(data)
    for stale in sorted(CLIP_DIR.glob("*.png"))[:-KEEP]:
        stale.unlink(missing_ok=True)
    return path


def latest() -> Optional[Path]:
    """The most recent screenshot: the clipboard image if there is one right now,
    else the newest one the watcher kept (or a saved Spectacle file, if newer)."""
    now = save_clipboard_image()
    if now is not None:
        return now
    pool = list(CLIP_DIR.glob("*.png")) + list(SCREENSHOT_DIR.glob("*.png"))
    pool = [p for p in pool if p.is_file()]
    return max(pool, key=lambda p: p.stat().st_mtime) if pool else None
