"""Structured audit log.

Append-only record of every classification and appeal, used both for
accountability and as grader-visible evidence via ``GET /log``. Backed by a
simple JSON file (a list of entries) at ``config.AUDIT_LOG_PATH``.
"""

import json

import config


def _read_all() -> list:
    """Read the full list of entries, recovering to [] on any problem."""
    try:
        with open(config.AUDIT_LOG_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return []
    return data if isinstance(data, list) else []


def write_audit_entry(entry: dict) -> None:
    """Append a structured ``entry`` to the audit log.

    Creates the file if it does not exist and recovers from a missing, empty, or
    malformed file by starting from an empty list. Writes UTF-8, pretty-printed.

    Expected submission-entry fields: event_type, content_id, creator_id,
    timestamp, attribution, confidence, llm_score, stylometric_score, label,
    status. (Appeal entries add their own fields in Milestone 5.)
    """
    entries = _read_all()
    entries.append(entry)
    with open(config.AUDIT_LOG_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2)


def get_audit_entries(limit: int = 20) -> list:
    """Return up to ``limit`` most-recent audit entries, newest first.

    Returns [] if the file does not exist or is malformed.
    """
    entries = _read_all()
    # Stored oldest-first (append order); reverse so newest comes first.
    newest_first = list(reversed(entries))
    if limit is None or limit < 0:
        return newest_first
    return newest_first[:limit]
