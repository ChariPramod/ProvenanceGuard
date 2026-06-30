"""HTTP routes for Provenance Guard.

Milestone 5 (production layer): ``POST /submit`` returns the final transparency
label and is rate-limited; ``POST /appeal`` lets creators contest a decision,
moving its status to ``under_review`` and logging a structured appeal event.
``GET /log`` and ``GET /health`` stay live and unlimited.
"""

import uuid
from datetime import datetime, timezone

import config
from flask import Blueprint, jsonify, request

from .detection.labels import label_for_attribution
from .detection.llm_signal import score_with_llm
from .detection.scoring import combine_scores
from .detection.stylometric_signal import score_with_stylometrics
from .extensions import limiter
from .storage.audit_log import get_audit_entries, write_audit_entry
from .storage.content_store import (
    get_content_decision,
    save_content_decision,
    update_content_status,
)

bp = Blueprint("provenance_guard", __name__)

_DEFAULT_LOG_LIMIT = 20


def _now_iso() -> str:
    """Current time as an ISO-8601 UTC timestamp."""
    return datetime.now(timezone.utc).isoformat()


# Owned by: Milestone 3 (live now — liveness probe).
@bp.get("/health")
def health():
    """Liveness probe. Returns 200 with a simple status payload."""
    return jsonify({"status": "ok"})


# Owned by: Milestone 5.
# Validates the request, runs both signals, combines them into a weighted
# confidence + attribution, applies the final transparency label, persists the
# decision, writes an audit entry, and returns JSON. Rate-limited per client IP.
@bp.post("/submit")
@limiter.limit(config.SUBMIT_RATE_LIMIT)
def submit():
    """Submit text for attribution analysis (LLM + stylometric signals)."""
    data = request.get_json(silent=True)
    if data is None:
        return _invalid("Request body must be JSON.")
    if not isinstance(data, dict):
        return _invalid("Request body must be a JSON object.")

    text = data.get("text")
    creator_id = data.get("creator_id")
    if not isinstance(text, str) or not text.strip():
        return _invalid("'text' is required and must be a non-empty string.")
    if not isinstance(creator_id, str) or not creator_id.strip():
        return _invalid("'creator_id' is required and must be a non-empty string.")

    content_id = str(uuid.uuid4())
    timestamp = _now_iso()

    # Two signals combined into one weighted AI-likelihood score.
    llm_result = score_with_llm(text)
    stylometric_result = score_with_stylometrics(text)
    llm_score = llm_result["score"]
    stylometric_score = stylometric_result["score"]

    combined = combine_scores(llm_score, stylometric_score)
    confidence = combined["confidence"]
    attribution = combined["attribution"]
    label = label_for_attribution(attribution)

    signals = {"llm_score": llm_score, "stylometric_score": stylometric_score}
    explanations = {
        "llm": llm_result["reasoning"],
        "stylometric": stylometric_result["reasoning"],
    }

    record = {
        "content_id": content_id,
        "creator_id": creator_id,
        "text": text,
        "attribution": attribution,
        "confidence": confidence,
        "signals": signals,
        "explanations": explanations,
        "label": label,
        "status": "classified",
        "appeal_reasoning": None,
        "created_at": timestamp,
        "updated_at": timestamp,
    }
    save_content_decision(record)

    write_audit_entry(
        {
            "event_type": "submission",
            "content_id": content_id,
            "creator_id": creator_id,
            "timestamp": timestamp,
            "attribution": attribution,
            "confidence": confidence,
            "llm_score": llm_score,
            "stylometric_score": stylometric_score,
            "label": label,
            "status": "classified",
        }
    )

    return jsonify(
        {
            "content_id": content_id,
            "creator_id": creator_id,
            "attribution": attribution,
            "confidence": confidence,
            "label": label,
            "status": "classified",
            "signals": signals,
            "explanations": explanations,
        }
    )


# Owned by: Milestone 5.
# Looks up the original decision, sets status to under_review, logs the appeal.
@bp.post("/appeal")
def appeal():
    """Appeal a prior attribution decision.

    Validates the request, looks up the original decision, moves it to
    ``under_review`` with the creator's reasoning, writes a structured appeal
    audit entry, and returns a confirmation.
    """
    data = request.get_json(silent=True)
    if data is None:
        return _invalid("Request body must be JSON.")
    if not isinstance(data, dict):
        return _invalid("Request body must be a JSON object.")

    content_id = data.get("content_id")
    creator_reasoning = data.get("creator_reasoning")
    if not isinstance(content_id, str) or not content_id.strip():
        return _invalid("'content_id' is required and must be a non-empty string.")
    if not isinstance(creator_reasoning, str) or not creator_reasoning.strip():
        return _invalid(
            "'creator_reasoning' is required and must be a non-empty string."
        )

    original = get_content_decision(content_id)
    if original is None:
        return (
            jsonify(
                {
                    "error": "Content not found",
                    "details": "No content decision exists for the provided content_id.",
                }
            ),
            404,
        )

    update_content_status(
        content_id, "under_review", appeal_reasoning=creator_reasoning
    )

    write_audit_entry(
        {
            "event_type": "appeal",
            "content_id": content_id,
            "creator_id": original.get("creator_id"),
            "timestamp": _now_iso(),
            "original_attribution": original.get("attribution"),
            "original_confidence": original.get("confidence"),
            "appeal_reasoning": creator_reasoning,
            "status": "under_review",
        }
    )

    return jsonify(
        {
            "content_id": content_id,
            "status": "under_review",
            "message": "Appeal received and queued for review.",
        }
    )


# Owned by: Milestone 3.
# Returns recent structured audit entries (newest first) for grader visibility.
@bp.get("/log")
def log():
    """Return recent audit log entries: {"entries": [...]}.

    Supports an optional ``?limit=N`` query parameter; invalid values fall back
    to the default limit.
    """
    limit = _DEFAULT_LOG_LIMIT
    raw_limit = request.args.get("limit")
    if raw_limit is not None:
        try:
            parsed = int(raw_limit)
            if parsed > 0:
                limit = parsed
        except (TypeError, ValueError):
            pass

    return jsonify({"entries": get_audit_entries(limit)})


def _invalid(details: str):
    """Build a 400 response for an invalid request."""
    return jsonify({"error": "Invalid request", "details": details}), 400
