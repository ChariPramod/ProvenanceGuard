"""Signal 2: Stylometric heuristics.

Pure-Python, deterministic features that estimate how "AI-like" a piece of text
reads. This signal does not call any external service and serves as a second
opinion to the LLM signal.

Score scale (shared with the LLM signal):
    0.0 = very human-like, 0.5 = uncertain / weak signal, 1.0 = very AI-like.
"""

import re

# Tokenizers (kept simple and dependency-free).
_WORD_RE = re.compile(r"[A-Za-z']+")
_SENTENCE_SPLIT_RE = re.compile(r"[.!?\n]+")
_PUNCTUATION_CHARS = set(".,!?:;'\"()-")

# Below this much text the stylometric features are unreliable, so we return a
# neutral score rather than pretend to have signal.
_MIN_WORDS = 30
_MIN_SENTENCES = 2

_REASONING = (
    "Stylometric score based on sentence-length variance, vocabulary "
    "diversity, punctuation density, and repetition."
)


def _clamp(value: float) -> float:
    """Clamp a numeric score into the [0.0, 1.0] range."""
    return max(0.0, min(1.0, float(value)))


def _empty_features() -> dict:
    """Feature block with all measurements zeroed."""
    return {
        "sentence_count": 0,
        "avg_sentence_length": 0.0,
        "sentence_length_variance": 0.0,
        "type_token_ratio": 0.0,
        "punctuation_density": 0.0,
        "repetition_ratio": 0.0,
    }


def _compute_features(text: str) -> dict:
    """Compute the stylometric feature block for ``text``."""
    features = _empty_features()

    words = _WORD_RE.findall(text)
    word_count = len(words)
    if word_count == 0:
        return features

    # Sentences: split on terminal punctuation / newlines, drop empties.
    raw_sentences = [s for s in _SENTENCE_SPLIT_RE.split(text) if s.strip()]
    sentence_count = len(raw_sentences)

    # Words per sentence (count words inside each detected sentence).
    words_per_sentence = [len(_WORD_RE.findall(s)) for s in raw_sentences]
    words_per_sentence = [n for n in words_per_sentence if n > 0]

    if words_per_sentence:
        avg_sentence_length = sum(words_per_sentence) / len(words_per_sentence)
        variance = sum(
            (n - avg_sentence_length) ** 2 for n in words_per_sentence
        ) / len(words_per_sentence)
    else:
        avg_sentence_length = 0.0
        variance = 0.0

    lowered = [w.lower() for w in words]
    unique_words = set(lowered)
    type_token_ratio = len(unique_words) / word_count

    # Repetition: share of word occurrences that are repeats of a word already
    # seen (i.e. total tokens minus distinct tokens, over total tokens).
    repetition_ratio = (word_count - len(unique_words)) / word_count

    total_chars = len(text)
    punctuation_count = sum(1 for ch in text if ch in _PUNCTUATION_CHARS)
    punctuation_density = punctuation_count / total_chars if total_chars else 0.0

    features.update(
        sentence_count=sentence_count,
        avg_sentence_length=round(avg_sentence_length, 4),
        sentence_length_variance=round(variance, 4),
        type_token_ratio=round(type_token_ratio, 4),
        punctuation_density=round(punctuation_density, 4),
        repetition_ratio=round(repetition_ratio, 4),
    )
    return features


def _score_from_features(features: dict, word_count: int) -> tuple[float, str]:
    """Derive a 0.0-1.0 AI-likelihood score from the feature block.

    Returns (score, reasoning). Very short text is treated as a weak signal and
    pinned near 0.5.
    """
    sentence_count = features["sentence_count"]
    if word_count < _MIN_WORDS or sentence_count < _MIN_SENTENCES:
        return 0.5, (
            "Text is too short for reliable stylometrics, so the stylometric "
            "signal returned a neutral score."
        )

    variance = features["sentence_length_variance"]
    ttr = features["type_token_ratio"]
    repetition = features["repetition_ratio"]
    punctuation = features["punctuation_density"]
    avg_len = features["avg_sentence_length"]

    score = 0.5

    # Uniform sentence lengths read as machine-like; varied lengths read human.
    if variance < 8:
        score += 0.15
    elif variance > 40:
        score -= 0.15

    # Low vocabulary diversity reads AI-like; rich vocabulary reads human.
    if ttr < 0.55:
        score += 0.15
    elif ttr > 0.75:
        score -= 0.10

    # Heavy repetition reads AI-like.
    if repetition > 0.20:
        score += 0.10

    # Sparse punctuation reads AI-like; varied/dense punctuation reads human.
    if punctuation < 0.015:
        score += 0.05
    elif punctuation > 0.05:
        score -= 0.05

    # Formal, even paragraph rhythm reads AI-like.
    if 14 <= avg_len <= 28 and variance < 20:
        score += 0.10

    return _clamp(score), _REASONING


def score_with_stylometrics(text: str) -> dict:
    """Score ``text`` for AI-likelihood using stylometric heuristics.

    Returns a fixed-shape dict, never raising on unusual input::

        {
            "score": float,          # 0.0-1.0; higher = more AI-like
            "features": { ... },     # the individual measurements
            "reasoning": "short explanation"
        }
    """
    if not isinstance(text, str) or not text.strip():
        return {
            "score": 0.5,
            "features": _empty_features(),
            "reasoning": (
                "Empty or invalid text, so the stylometric signal returned a "
                "neutral score."
            ),
        }

    features = _compute_features(text)
    word_count = len(_WORD_RE.findall(text))
    score, reasoning = _score_from_features(features, word_count)

    return {"score": score, "features": features, "reasoning": reasoning}
