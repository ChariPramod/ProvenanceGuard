"""Stylometric signal tests (Milestone 4).

Checks the contract (keys, score range), the weak-signal behavior on very short
text, and that stylistically different paragraphs produce different scores.
Assertions check ranges / relative differences rather than brittle exact values.
"""

from provenance_guard.detection.stylometric_signal import score_with_stylometrics

_REQUIRED_FEATURE_KEYS = {
    "sentence_count",
    "avg_sentence_length",
    "sentence_length_variance",
    "type_token_ratio",
    "punctuation_density",
    "repetition_ratio",
}

# A uniform, formal, repetitive paragraph (reads AI-like).
UNIFORM_TEXT = (
    "The system processes the data efficiently. The system stores the data "
    "securely. The system reports the data clearly. The system protects the "
    "data fully. The system handles the data reliably. The system manages the "
    "data carefully."
)

# A casual, irregular paragraph with varied punctuation (reads human).
CASUAL_TEXT = (
    "ok honestly?? i dunno man, that movie was kinda WILD lol — like, i wasn't "
    "expecting the twist at all, and my brother (who NEVER likes anything) "
    "actually loved it. we grabbed tacos after, talked for hours, good night tbh."
)


def test_returns_required_keys():
    """The result has score, features (with all keys), and reasoning."""
    result = score_with_stylometrics(UNIFORM_TEXT)
    assert set(result.keys()) == {"score", "features", "reasoning"}
    assert _REQUIRED_FEATURE_KEYS.issubset(result["features"].keys())
    assert isinstance(result["reasoning"], str) and result["reasoning"]


def test_score_within_range():
    """Score is always a float in [0.0, 1.0]."""
    for text in (UNIFORM_TEXT, CASUAL_TEXT):
        score = score_with_stylometrics(text)["score"]
        assert isinstance(score, float)
        assert 0.0 <= score <= 1.0


def test_very_short_text_is_neutral():
    """Too-short text returns approximately 0.5 (weak signal)."""
    result = score_with_stylometrics("Hello there. How are you?")
    assert result["score"] == 0.5


def test_empty_text_is_safe_and_neutral():
    """Empty / whitespace text never raises and returns a neutral score."""
    assert score_with_stylometrics("")["score"] == 0.5
    assert score_with_stylometrics("   ")["score"] == 0.5


def test_uniform_and_casual_differ():
    """A polished uniform paragraph scores more AI-like than a casual one."""
    uniform = score_with_stylometrics(UNIFORM_TEXT)["score"]
    casual = score_with_stylometrics(CASUAL_TEXT)["score"]
    assert uniform > casual
