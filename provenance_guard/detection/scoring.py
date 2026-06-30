"""Confidence scoring.

Combines the individual signal scores into a single confidence score and maps
that score to an attribution. See planning.md "Confidence and Attribution Plan".

All scores share one scale: 0.0 = very human-like, 0.5 = uncertain, 1.0 = very
AI-like. The reported ``confidence`` IS the combined AI-likelihood score.
"""

# Attribution thresholds (on the combined 0.0-1.0 score).
LIKELY_AI_THRESHOLD = 0.75
LIKELY_HUMAN_THRESHOLD = 0.25

# Signal combination weights.
LLM_WEIGHT = 0.6
STYLOMETRIC_WEIGHT = 0.4

# Neutral fallback used when an input score is not a valid number.
_FALLBACK_SCORE = 0.5


def _safe_clamp(value: float) -> float:
    """Convert ``value`` to a float in [0.0, 1.0], falling back to 0.5.

    Never raises: invalid or non-numeric input resolves to the neutral fallback.
    """
    try:
        score = float(value)
    except (TypeError, ValueError):
        return _FALLBACK_SCORE
    if score != score:  # NaN guard
        return _FALLBACK_SCORE
    return max(0.0, min(1.0, score))


def attribution_for_score(score: float) -> str:
    """Map a 0.0-1.0 AI-likelihood score to an attribution.

    >= LIKELY_AI_THRESHOLD -> "likely_ai"; <= LIKELY_HUMAN_THRESHOLD ->
    "likely_human"; otherwise "uncertain".
    """
    if score >= LIKELY_AI_THRESHOLD:
        return "likely_ai"
    if score <= LIKELY_HUMAN_THRESHOLD:
        return "likely_human"
    return "uncertain"


def combine_scores(llm_score: float, stylometric_score: float) -> dict:
    """Combine the two signal scores into a confidence + attribution.

    Behavior::

        combined = LLM_WEIGHT * llm_score + STYLOMETRIC_WEIGHT * stylometric_score

        combined >= LIKELY_AI_THRESHOLD    -> attribution = "likely_ai"
        combined <= LIKELY_HUMAN_THRESHOLD -> attribution = "likely_human"
        otherwise                          -> attribution = "uncertain"

    Inputs are clamped to [0.0, 1.0]; invalid inputs fall back to 0.5. The
    combined score and confidence are rounded to 4 decimal places, and
    ``confidence`` equals ``combined_score`` for this project.

    Return shape::

        {
            "combined_score": float,
            "attribution": "likely_ai | likely_human | uncertain",
            "confidence": float,
            "weights": {"llm": 0.6, "stylometric": 0.4}
        }
    """
    llm = _safe_clamp(llm_score)
    stylometric = _safe_clamp(stylometric_score)

    combined = round(LLM_WEIGHT * llm + STYLOMETRIC_WEIGHT * stylometric, 4)
    attribution = attribution_for_score(combined)

    return {
        "combined_score": combined,
        "attribution": attribution,
        "confidence": combined,
        "weights": {"llm": LLM_WEIGHT, "stylometric": STYLOMETRIC_WEIGHT},
    }
