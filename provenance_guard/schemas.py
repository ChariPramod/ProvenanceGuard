"""Request and response shapes for the API.

These are documentation-only reference shapes. The authoritative contract also
lives in planning.md "API Contract". Values are placeholders that show the field
names and types, not real data. Request validation is enforced in routes.py.

Validation notes for POST /submit (enforced in routes.py):
    - Request body must be JSON.
    - "text" is required and must be a non-empty string.
    - "creator_id" is required and must be a non-empty string.
    - Invalid input returns HTTP 400 with {"error", "details"}.
    - Rate limited to 10/min and 100/day per client IP; exceeding returns 429.

Validation notes for POST /appeal (enforced in routes.py):
    - Request body must be JSON.
    - "content_id" is required and must be a non-empty string.
    - "creator_reasoning" is required and must be a non-empty string.
    - Invalid input returns HTTP 400 with {"error", "details"}.
    - Unknown content_id returns HTTP 404 with {"error", "details"}.

Milestone note: as of Milestone 4 both signals run. ``confidence`` is the
combined AI-likelihood score (0.6 * llm_score + 0.4 * stylometric_score), where
high values are more AI-like and low values are more human-like.
``signals.stylometric_score`` is a float and ``explanations.stylometric`` is a
real explanation string. As of Milestone 5, ``label`` is the final transparency
label text (see detection/labels.py), not a placeholder.
"""

# --- POST /submit ----------------------------------------------------------
SUBMIT_REQUEST = {
    "text": "string",
    "creator_id": "string",
}

SUBMIT_RESPONSE = {
    "content_id": "uuid",
    "creator_id": "string",
    "attribution": "likely_ai | likely_human | uncertain",
    "confidence": 0.0,  # combined AI-likelihood score (high = more AI-like)
    "label": "string",
    "status": "classified",
    "signals": {
        "llm_score": 0.0,
        "stylometric_score": 0.0,
    },
    "explanations": {
        "llm": "short reason",
        "stylometric": "short reason",
    },
}

# --- POST /appeal ----------------------------------------------------------
APPEAL_REQUEST = {
    "content_id": "uuid",
    "creator_reasoning": "string",
}

APPEAL_RESPONSE = {
    "content_id": "uuid",
    "status": "under_review",
    "message": "Appeal received and queued for review.",
}

# --- Error shapes ----------------------------------------------------------
ERROR_400 = {
    "error": "Invalid request",
    "details": "specific explanation",
}

ERROR_404 = {
    "error": "Content not found",
    "details": "No content decision exists for the provided content_id.",
}
