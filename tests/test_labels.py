"""Transparency label tests (Milestone 5).

Verify label_for_attribution returns the exact final label text for each
attribution and falls back to the uncertain label for unknown input.
"""

from provenance_guard.detection.labels import (
    LABEL_HIGH_CONFIDENCE_AI,
    LABEL_HIGH_CONFIDENCE_HUMAN,
    LABEL_UNCERTAIN,
    label_for_attribution,
)

# The exact required strings, restated here so the test fails loudly if the
# constants are ever edited.
EXACT_AI = (
    "This work shows strong signs of being AI-generated. This label is based on "
    "automated analysis and may not be perfect."
)
EXACT_HUMAN = (
    "This work shows strong signs of being human-written. This label is based on "
    "automated analysis and may not be perfect."
)
EXACT_UNCERTAIN = (
    "We could not confidently determine whether this work was human-written or "
    "AI-generated. No final attribution should be assumed from this result."
)


def test_constants_match_exact_text():
    assert LABEL_HIGH_CONFIDENCE_AI == EXACT_AI
    assert LABEL_HIGH_CONFIDENCE_HUMAN == EXACT_HUMAN
    assert LABEL_UNCERTAIN == EXACT_UNCERTAIN


def test_likely_ai_label():
    assert label_for_attribution("likely_ai") == EXACT_AI


def test_likely_human_label():
    assert label_for_attribution("likely_human") == EXACT_HUMAN


def test_uncertain_label():
    assert label_for_attribution("uncertain") == EXACT_UNCERTAIN


def test_invalid_attribution_falls_back_to_uncertain():
    assert label_for_attribution("nonsense") == EXACT_UNCERTAIN
    assert label_for_attribution("") == EXACT_UNCERTAIN
    assert label_for_attribution(None) == EXACT_UNCERTAIN
