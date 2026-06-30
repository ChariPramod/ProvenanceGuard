"""Signal 1: Groq LLM classifier.

Uses Groq's ``llama-3.3-70b-versatile`` to estimate the likelihood that a piece
of text was AI-generated. This is the broad, semantic signal in the pipeline.

The function is defensive by design: a missing API key, a network failure, or an
unparseable model response all resolve to a neutral fallback (score 0.5) so that
``POST /submit`` never crashes on an LLM problem.
"""

import json

import config

# Neutral fallback used whenever the LLM signal cannot produce a real score.
_FALLBACK_SCORE = 0.5

_SYSTEM_PROMPT = (
    "You are an AI-text detector. Decide whether the submitted text appears to "
    "be AI-generated, human-written, or uncertain. Respond with JSON ONLY, no "
    "prose and no markdown fences, in exactly this shape:\n"
    '{"score": 0.0, "raw_label": "ai | human | uncertain", '
    '"reasoning": "short explanation"}\n'
    "score is a float from 0.0 to 1.0 where 1.0 means clearly AI-generated and "
    "0.0 means clearly human-written. raw_label must be one of: ai, human, "
    "uncertain. Keep reasoning to one short sentence."
)


def _fallback(reasoning: str) -> dict:
    """Build a neutral fallback result with the given explanation."""
    return {
        "score": _FALLBACK_SCORE,
        "reasoning": reasoning,
        "raw_label": "uncertain",
    }


def _clamp(value: float) -> float:
    """Clamp a numeric score into the [0.0, 1.0] range."""
    return max(0.0, min(1.0, float(value)))


def score_with_llm(text: str) -> dict:
    """Score ``text`` for AI-likelihood using the Groq LLM.

    Returns a dict with a fixed shape regardless of what the model does::

        {
            "score": float,        # 0.0-1.0; higher = more AI-like
            "reasoning": "short explanation",
            "raw_label": "ai | human | uncertain"
        }

    On a missing API key, a failed Groq call, or an unparseable response, a
    neutral fallback (``score`` 0.5, ``raw_label`` "uncertain") is returned.
    """
    if not config.GROQ_API_KEY:
        return _fallback(
            "Groq API key was not configured, so the LLM signal returned a "
            "neutral fallback score."
        )

    try:
        from groq import Groq

        client = Groq(api_key=config.GROQ_API_KEY)
        completion = client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=[
                {"role": "system", "content": _SYSTEM_PROMPT},
                {"role": "user", "content": text},
            ],
            temperature=0,
            response_format={"type": "json_object"},
        )
        raw = completion.choices[0].message.content
    except Exception:
        return _fallback(
            "Groq API call failed, so the LLM signal returned a neutral "
            "fallback score."
        )

    # Parse and normalize the model's JSON defensively.
    try:
        data = json.loads(raw)
        score = _clamp(data["score"])
        raw_label = data.get("raw_label", "uncertain")
        if raw_label not in {"ai", "human", "uncertain"}:
            raw_label = "uncertain"
        reasoning = str(data.get("reasoning", "")).strip() or "No reasoning provided."
    except (json.JSONDecodeError, KeyError, TypeError, ValueError):
        return _fallback(
            "Groq response could not be parsed, so the LLM signal returned a "
            "neutral fallback score."
        )

    return {"score": score, "reasoning": reasoning, "raw_label": raw_label}
