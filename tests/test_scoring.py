"""Scoring tests (Milestone 4).

Exercise combine_scores: the weighted combination, threshold-based attribution,
and safe fallback on invalid inputs.
"""

import pytest

from provenance_guard.detection.scoring import (
    LIKELY_AI_THRESHOLD,
    LIKELY_HUMAN_THRESHOLD,
    combine_scores,
)


def test_combined_score_high_ai():
    """High signal scores -> likely_ai, combined around 0.86."""
    result = combine_scores(llm_score=0.9, stylometric_score=0.8)
    # 0.6 * 0.9 + 0.4 * 0.8 = 0.86
    assert result["combined_score"] == pytest.approx(0.86, abs=1e-4)
    assert result["confidence"] == result["combined_score"]
    assert result["confidence"] >= LIKELY_AI_THRESHOLD
    assert result["attribution"] == "likely_ai"
    assert result["weights"] == {"llm": 0.6, "stylometric": 0.4}


def test_combined_score_low_ai():
    """Low signal scores -> likely_human, combined around 0.14."""
    result = combine_scores(llm_score=0.1, stylometric_score=0.2)
    # 0.6 * 0.1 + 0.4 * 0.2 = 0.14
    assert result["combined_score"] == pytest.approx(0.14, abs=1e-4)
    assert result["confidence"] <= LIKELY_HUMAN_THRESHOLD
    assert result["attribution"] == "likely_human"


def test_uncertain_middle_score():
    """Mid-range signal scores -> uncertain, combined 0.5."""
    result = combine_scores(llm_score=0.5, stylometric_score=0.5)
    assert result["combined_score"] == pytest.approx(0.5, abs=1e-4)
    assert LIKELY_HUMAN_THRESHOLD < result["confidence"] < LIKELY_AI_THRESHOLD
    assert result["attribution"] == "uncertain"


def test_invalid_inputs_fall_back_safely():
    """Non-numeric / None inputs fall back to 0.5 each instead of crashing."""
    result = combine_scores(llm_score="not a number", stylometric_score=None)
    # Both clamp to 0.5 -> combined 0.5 -> uncertain.
    assert result["combined_score"] == pytest.approx(0.5, abs=1e-4)
    assert result["attribution"] == "uncertain"


def test_out_of_range_inputs_are_clamped():
    """Scores outside [0, 1] are clamped before combining."""
    result = combine_scores(llm_score=5.0, stylometric_score=-2.0)
    # Clamps to 1.0 and 0.0 -> 0.6 * 1.0 + 0.4 * 0.0 = 0.6.
    assert result["combined_score"] == pytest.approx(0.6, abs=1e-4)
    assert result["attribution"] == "uncertain"
