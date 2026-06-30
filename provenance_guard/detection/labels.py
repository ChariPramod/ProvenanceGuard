"""Transparency labels.

Maps an attribution to the exact, human-readable label text shown to creators.
The label strings here must stay byte-for-byte identical to the table in
README.md and planning.md.
"""

LABEL_HIGH_CONFIDENCE_AI = (
    "This work shows strong signs of being AI-generated. This label is based on "
    "automated analysis and may not be perfect."
)

LABEL_HIGH_CONFIDENCE_HUMAN = (
    "This work shows strong signs of being human-written. This label is based "
    "on automated analysis and may not be perfect."
)

LABEL_UNCERTAIN = (
    "We could not confidently determine whether this work was human-written or "
    "AI-generated. No final attribution should be assumed from this result."
)


_LABELS_BY_ATTRIBUTION = {
    "likely_ai": LABEL_HIGH_CONFIDENCE_AI,
    "likely_human": LABEL_HIGH_CONFIDENCE_HUMAN,
    "uncertain": LABEL_UNCERTAIN,
}


def label_for_attribution(attribution: str) -> str:
    """Return the transparency label text for an attribution.

    Mapping::

        "likely_ai"    -> LABEL_HIGH_CONFIDENCE_AI
        "likely_human" -> LABEL_HIGH_CONFIDENCE_HUMAN
        "uncertain"    -> LABEL_UNCERTAIN

    Any unknown or invalid attribution falls back to the uncertain label. Never
    raises.
    """
    return _LABELS_BY_ATTRIBUTION.get(attribution, LABEL_UNCERTAIN)
