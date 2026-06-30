"""Content decision store.

Holds the per-submission decision record so it can be looked up later (for
example, when a creator appeals). Backed by a simple JSON object keyed by
``content_id`` at ``config.CONTENT_STORE_PATH``.
"""

import json
from datetime import datetime, timezone

import config


def _read_all() -> dict:
    """Read the full content map, recovering to {} on any problem."""
    try:
        with open(config.CONTENT_STORE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_all(records: dict) -> None:
    """Persist the full content map, UTF-8 and pretty-printed."""
    with open(config.CONTENT_STORE_PATH, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)


def save_content_decision(record: dict) -> None:
    """Store a decision ``record`` keyed by its ``content_id``.

    Creates the file if it does not exist and recovers from a malformed file by
    starting from an empty object.
    """
    records = _read_all()
    records[record["content_id"]] = record
    _write_all(records)


def get_content_decision(content_id: str) -> dict | None:
    """Return the stored record for ``content_id``, or None if missing."""
    return _read_all().get(content_id)


def update_content_status(
    content_id: str,
    status: str,
    appeal_reasoning: str | None = None,
) -> dict | None:
    """Update a stored decision's ``status`` and ``updated_at``.

    Optionally records ``appeal_reasoning`` (used by the Milestone 5 appeal
    flow). Returns the updated record, or None if ``content_id`` is unknown.

    This is storage infrastructure only — ``POST /appeal`` is not wired to it
    until Milestone 5.
    """
    records = _read_all()
    record = records.get(content_id)
    if record is None:
        return None

    record["status"] = status
    record["updated_at"] = datetime.now(timezone.utc).isoformat()
    if appeal_reasoning is not None:
        record["appeal_reasoning"] = appeal_reasoning

    records[content_id] = record
    _write_all(records)
    return record
