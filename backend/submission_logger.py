"""File-based submission logger — always-on fallback channel.

Even if neither SMTP nor Telegram is configured, every valid form submission
gets written here so that nothing is lost. One line of JSON per submission
(JSONL), images saved to a per-submission subdirectory.

Layout on disk:

    /opt/elteli/backend/
        submissions.log                 # JSON Lines
        submissions/
            20260423-141732-a3f1/       # per-submission folder
                photo1.jpg
                photo2.jpg

Each line in submissions.log looks like:

    {"id": "20260423-141732-a3f1", "ts": "2026-04-23T14:17:32+00:00",
     "name": "...", "email": "...", "phone": "...", "message": "...",
     "lang": "de", "client_ip": "...", "attachments": ["photo1.jpg","photo2.jpg"],
     "attachments_dir": "submissions/20260423-141732-a3f1"}

Reading it later: `tail -n 20 submissions.log | jq .` — done.
"""

from __future__ import annotations

import json
import logging
import os
import secrets
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from typing import Iterable

from config import settings

logger = logging.getLogger(__name__)

# Serialize writes so concurrent requests can't interleave JSONL lines.
_lock = Lock()


def _paths() -> tuple[Path, Path]:
    """Return (log_file_path, submissions_dir_path), resolving relative paths
    against the backend's working directory (current working dir when uvicorn
    starts). In production systemd sets WorkingDirectory=/opt/elteli/backend."""
    base = Path.cwd()
    log_file = Path(settings.submissions_log_path)
    sub_dir = Path(settings.submissions_dir)
    if not log_file.is_absolute():
        log_file = base / log_file
    if not sub_dir.is_absolute():
        sub_dir = base / sub_dir
    return log_file, sub_dir


def log_submission(
    *,
    name: str,
    email: str,
    phone: str,
    message: str,
    lang: str,
    client_ip: str,
    attachments: Iterable[tuple[str, bytes, str]] = (),
) -> str:
    """Persist a submission to disk. Returns the submission ID.

    Raises OSError if the log file or directory cannot be written.
    """
    log_file, sub_dir = _paths()
    attachments_list = list(attachments)

    now = datetime.now(timezone.utc)
    short = secrets.token_hex(2)  # 4 hex chars = 65k combos, enough
    submission_id = now.strftime("%Y%m%d-%H%M%S") + "-" + short

    attachment_names: list[str] = []
    if attachments_list:
        per_sub_dir = sub_dir / submission_id
        per_sub_dir.mkdir(parents=True, exist_ok=True)
        for filename, content, _mime in attachments_list:
            safe = filename or "unnamed"
            target = per_sub_dir / safe
            # Avoid accidental clobber if two uploads have the same filename.
            if target.exists():
                stem = target.stem
                suffix = target.suffix
                target = per_sub_dir / f"{stem}_{secrets.token_hex(2)}{suffix}"
            with open(target, "wb") as f:
                f.write(content)
            attachment_names.append(target.name)

    entry = {
        "id": submission_id,
        "ts": now.isoformat(timespec="seconds"),
        "name": name,
        "email": email,
        "phone": phone,
        "message": message,
        "lang": lang,
        "client_ip": client_ip,
        "attachments": attachment_names,
        "attachments_dir": (
            f"{sub_dir.name}/{submission_id}" if attachment_names else None
        ),
    }

    line = json.dumps(entry, ensure_ascii=False) + "\n"
    log_file.parent.mkdir(parents=True, exist_ok=True)
    with _lock:
        # Open in append-binary mode with fsync to survive power loss on the Pi.
        with open(log_file, "ab") as f:
            f.write(line.encode("utf-8"))
            f.flush()
            try:
                os.fsync(f.fileno())
            except OSError:
                # fsync can fail on some filesystems — not fatal.
                pass

    logger.info(
        "Submission logged to file: id=%s, attachments=%d",
        submission_id,
        len(attachment_names),
    )
    return submission_id
