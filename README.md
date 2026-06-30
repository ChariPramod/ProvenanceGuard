# Provenance Guard

## Project Overview

Provenance Guard is a Flask backend for creative-sharing platforms. It analyzes
submitted text using multiple signals, returns an attribution label with a
confidence score, logs the decision, and gives creators an appeal path. It does
**not** claim perfect AI detection — the goal is to provide attribution
*context* that informs moderation and creator trust, while staying deliberately
cautious about labeling human writing as AI-generated.

## Required Features Checklist

- [x] Content submission endpoint (`POST /submit`)
- [x] Multi-signal detection pipeline (LLM + stylometric)
- [x] Confidence scoring with uncertainty — weighted combined score
- [x] Transparency label — final exact labels
- [x] Appeals workflow (`POST /appeal`)
- [x] Rate limiting on submission — 10/min and 100/day per IP
- [x] Structured audit log
- [x] `GET /log` endpoint
- [x] README evidence (this document)

## Architecture Overview

**Submission flow — `POST /submit`:** the endpoint receives `text` and
`creator_id`, validates the input, generates a `content_id` (`uuid4`), calls the
Groq LLM signal, calls the stylometric signal, combines the two scores into a
single confidence, maps the resulting attribution to a transparency label,
stores the content decision, writes a submission entry to the audit log, and
returns JSON.

**Appeal flow — `POST /appeal`:** the endpoint receives `content_id` and
`creator_reasoning`, validates the input, looks up the stored content decision,
updates its status to `under_review`, writes an appeal entry to the audit log,
and returns a confirmation. No automated reclassification is performed.

The detailed architecture narrative and ASCII diagram live in
[planning.md](planning.md).

## Detection Signals

### Signal 1: Groq LLM classifier

- **What it measures:** Holistic semantic and stylistic likelihood that the text
  was AI-generated, using `llama-3.3-70b-versatile` via Groq. Returns a
  `0.0–1.0` score where higher means more AI-like.
- **Why it was chosen:** Captures broad, hard-to-engineer signals (phrasing,
  hedging, generic structure) that simple heuristics miss, across many genres
  without per-genre tuning.
- **What it misses:** Non-deterministic and can vary run to run; unreliable on
  very short text; may carry model bias against formal, academic, or non-native
  English writing.
- **Fallback behavior:** If `GROQ_API_KEY` is missing, the API call fails, or the
  model response cannot be parsed, the signal returns a neutral **`0.5`** score
  with an explanatory `reasoning` string instead of raising. This keeps
  `POST /submit` working even with no key or during an outage.

### Signal 2: Stylometric heuristics

- **What it measures:** Pure-Python, deterministic features describing how
  "AI-like" the text reads. Returns a `0.0–1.0` score (higher = more AI-like).
  The features are:
  - `sentence_count` — number of detected sentences.
  - `avg_sentence_length` — average words per sentence.
  - `sentence_length_variance` — variance of words per sentence (uniform reads
    AI-like).
  - `type_token_ratio` — unique words / total words (low diversity reads
    AI-like).
  - `punctuation_density` — punctuation characters / total characters.
  - `repetition_ratio` — repeated words / total words.
- **Why it was chosen:** Deterministic, transparent, fast, and free; gives a
  second opinion that does not depend on an external model and cannot be swayed
  by the same failure modes as the LLM.
- **What it misses:** Easily fooled by lightly edited AI text; penalizes
  intentionally repetitive or highly formal human writing; needs a minimum
  amount of text (≥30 words / ≥2 sentences) before it commits, returning ~0.5
  otherwise.

## Confidence Scoring

`llm_score`, `stylometric_score`, and the combined `confidence` are all on the
same **`0.0`–`1.0`** scale:

- **Higher** means more **AI-like**.
- **Lower** means more **human-like**.
- **Around `0.5`** means **uncertain**.

The API field is named `confidence` for the project contract, but it represents
the **combined AI-likelihood**, not a generic certainty number. The combination
formula is:

```
combined_score = 0.6 * llm_score + 0.4 * stylometric_score
```

The LLM signal is weighted slightly higher because it captures broader semantic
cues, while the stylometric signal keeps the system from relying on a single
detector. Attribution is then mapped by threshold:

| Combined score | Attribution    |
| -------------- | -------------- |
| `>= 0.75`      | `likely_ai`    |
| `<= 0.25`      | `likely_human` |
| otherwise      | `uncertain`    |

**Why the uncertain band is wide (0.25–0.75):** false positives against human
creators are worse than false negatives. Wrongly telling a human their work
looks machine-generated is a more harmful error than missing some AI text, so
borderline cases are deliberately *not* labeled confidently.

## Example Submissions and Scores

The two responses below are **real local sample outputs** selected from a wider
candidate set by [scripts/generate_evidence.py](scripts/generate_evidence.py)
(the script submits all candidates and picks the pair with the largest
confidence gap). They are local samples, not universal results.

> **LLM mode for these samples:** these local examples were generated **without
> a Groq API key**, so the LLM signal used its neutral **`0.5` fallback** for
> both inputs. The score difference comes only from the **stylometric** signal.
> With a live Groq key, the LLM signal would likely create a wider spread.

| Example                       | Attribution | Confidence | LLM Score | Stylometric Score | Notes                                                                       |
| ----------------------------- | ----------- | ---------- | --------- | ----------------- | --------------------------------------------------------------------------- |
| Uniform essay-style paragraph | `uncertain` | `0.66`     | `0.5`     | `0.90`            | Highly uniform sentence lengths and heavy repetition read AI-like.          |
| Casual ramen complaint        | `uncertain` | `0.40`     | `0.5`     | `0.25`            | Irregular sentences, casual punctuation, and high vocabulary diversity.     |

The confidence gap here is **0.26** (`0.66` vs `0.40`) — a noticeably wider
spread than a borderline pair, driven entirely by the stylometric signal.

Inputs used:

- **Uniform essay-style paragraph (more AI-like):** *"The system processes the
  data efficiently. The system stores the data securely. The system reports the
  data clearly. The system protects the data fully. The system handles the data
  reliably. The system manages the data carefully and consistently."*
- **Casual ramen complaint (more human-like):** *"ok so i finally tried that new
  ramen place downtown and honestly? underwhelming. the broth was fine but they
  put WAY too much sodium in it and i was thirsty for like three hours after. my
  friend got the spicy version and said it was better. probably won't go back
  unless someone drags me there"*

Both still land in `uncertain` because the `0.5` LLM fallback caps how far the
combined score can move — the system honestly reports "not sure" rather than
overclaiming. Even so, the uniform machine-like paragraph scores a clearly
higher combined confidence (`0.66` vs `0.40`), which is the intended direction.

## Transparency Labels

| Result Type           | Exact Label Text                                                                                                                                   |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| High-confidence AI    | "This work shows strong signs of being AI-generated. This label is based on automated analysis and may not be perfect."                            |
| High-confidence human | "This work shows strong signs of being human-written. This label is based on automated analysis and may not be perfect."                           |
| Uncertain             | "We could not confidently determine whether this work was human-written or AI-generated. No final attribution should be assumed from this result." |

## Appeals Workflow

- **Endpoint:** `POST /appeal`
- **Request fields:**
  - `content_id` — the id returned by `POST /submit`.
  - `creator_reasoning` — the creator's explanation.
- An unknown `content_id` returns **`404`**.
- An empty or missing `creator_reasoning` (or `content_id`) returns **`400`**.
- A successful appeal updates the content's status to **`under_review`** and
  stores the reasoning with a refreshed `updated_at`.
- The appeal is written to the audit log as an `appeal` event, carrying the
  original attribution and confidence.
- **No automated reclassification is performed** — an appeal flags the content
  for human review, it does not re-run or override the decision.

```json
{
  "content_id": "uuid",
  "status": "under_review",
  "message": "Appeal received and queued for review."
}
```

## Rate Limiting

- **Endpoint:** `POST /submit` (only — `/health` and `/log` are not limited).
- **Limit:** **10 per minute and 100 per day per client IP** (keyed on the
  remote address). Exceeding the limit returns HTTP **`429`**.
- **Local storage:** Flask-Limiter `memory://` (a shared backend such as Redis
  would be needed across multiple processes in production).
- **Reasoning:**
  - Normal creators are unlikely to submit more than 10 pieces per minute.
  - 100/day supports realistic use and testing.
  - The minute (burst) limit blocks scripts from flooding the endpoint.
  - The daily limit blocks sustained abuse and runaway LLM costs.

**Real local rate-limit output** (12 quick submissions via the evidence script):

```
200
200
200
200
200
200
200
200
200
200
429
429
```

The first 10 requests succeed; the 11th onward are rejected with `429`.

## Audit Log Evidence

The structured audit log records every submission and appeal, viewable via
`GET /log`. The entries below are **real local output** from
[scripts/generate_evidence.py](scripts/generate_evidence.py), focused on the two
example submissions plus an appeal of the more AI-like one (newest first).
Generated with no `GROQ_API_KEY`, so `llm_score` is the `0.5` fallback. (The
`stylometric_score` `0.24999999999999997` is the raw, unrounded value as the API
returns it; the prose table above rounds it to `0.25`.)

```json
{
  "entries": [
    {
      "appeal_reasoning": "I wrote this myself. It reads formally and uniformly because that is the register I was aiming for, not because it is machine-generated.",
      "content_id": "12c8f7f4-05b3-49b5-ba54-9bf1c5dea117",
      "creator_id": "uniform-author",
      "event_type": "appeal",
      "original_attribution": "uncertain",
      "original_confidence": 0.66,
      "status": "under_review",
      "timestamp": "2026-06-30T05:18:17.932248+00:00"
    },
    {
      "attribution": "uncertain",
      "content_id": "acb13f7d-d92a-4bbf-bfa8-c51d2450f786",
      "creator_id": "casual-author",
      "confidence": 0.4,
      "event_type": "submission",
      "label": "We could not confidently determine whether this work was human-written or AI-generated. No final attribution should be assumed from this result.",
      "llm_score": 0.5,
      "status": "classified",
      "stylometric_score": 0.24999999999999997,
      "timestamp": "2026-06-30T05:18:17.928671+00:00"
    },
    {
      "attribution": "uncertain",
      "content_id": "12c8f7f4-05b3-49b5-ba54-9bf1c5dea117",
      "creator_id": "uniform-author",
      "confidence": 0.66,
      "event_type": "submission",
      "label": "We could not confidently determine whether this work was human-written or AI-generated. No final attribution should be assumed from this result.",
      "llm_score": 0.5,
      "status": "classified",
      "stylometric_score": 0.9,
      "timestamp": "2026-06-30T05:18:17.928197+00:00"
    }
  ]
}
```

> To regenerate this evidence yourself: `python scripts/generate_evidence.py`
> (with the venv active). Set `GROQ_API_KEY` first to capture live LLM scores.
> The script submits a full candidate set and auto-selects the widest-gap pair.

## Known Limitations

This is a two-signal heuristic system, **not a production-grade AI detector**,
and should never be treated as proof. Each limitation traces back to one or both
signals:

- **Very short text** may be scored as `uncertain` because the *stylometric*
  signal deliberately returns ~0.5 below ~30 words, and the *LLM* signal is also
  unreliable on short input.
- **Poetry or intentionally repetitive writing** may look AI-like to the
  *stylometric* signal because of low sentence-length variance and high
  repetition.
- **Formal academic human writing** may score higher because its uniform,
  polished sentences read AI-like to the *stylometric* signal and can trip the
  *LLM* signal's "generic phrasing" cues.
- **Non-native English writing** may be misclassified because structured or
  formal phrasing reads AI-like to the *stylometric* signal and can bias the
  *LLM* signal.
- **Lightly edited AI text** may land in the `uncertain` range because light
  human edits break the uniform patterns the *stylometric* signal relies on and
  can soften the cues the *LLM* signal keys on.

## Spec Reflection

**One way the spec helped.** Writing the planning spec before coding made the
implementation markedly easier because the API contracts, score thresholds,
audit-log schema, and appeal flow were all defined up front. During Milestones
3–5 there was very little ambiguity to resolve mid-implementation: the route
shapes, the `0.6 / 0.4` weighting, the `0.75 / 0.25` thresholds, and the exact
audit fields were already settled, so each milestone was mostly a matter of
filling in agreed-upon contracts rather than redesigning them.

**One way the implementation diverged from the spec, and why.** Rate limiting
was implemented through a separate `provenance_guard/extensions.py` module that
holds the Flask-Limiter singleton, rather than wiring the limiter directly into
`routes.py` or `__init__.py` as a first sketch might. This kept limiter
initialization clean (the singleton is created once, bound to each app via
`init_app`, and applied to `/submit` with a single decorator) and — importantly
— made it easy to reset limiter state between tests, so the rate-limit test does
not leak counters into the other tests. The behavior matches the spec; only the
structure is a little more modular than originally sketched.

## AI Usage

This project was built with Claude Code as a pair-programmer across the
milestones. Honest examples:

**1. Project scaffolding (Milestones 1–2).**
- *Direction to AI:* Scaffold the Flask project structure, `planning.md`, README
  sections, placeholder modules, tests, and docs.
- *What it produced:* A repo skeleton with `app.py`, routes, detection modules,
  storage modules, schemas, tests, and milestone docs.
- *What I revised/checked:* Verified the placeholders were milestone-scoped, that
  the three transparency labels matched exactly across files, and that
  `config.py` did not require `GROQ_API_KEY` at import time.

**2. Submit endpoint + first signal (Milestone 3).**
- *Direction to AI:* Implement `/submit`, the Groq LLM signal with a safe
  fallback, a JSON audit log, a content store, and tests.
- *What it produced:* A working `/submit` endpoint, a deterministic `0.5`
  fallback when no Groq key is configured, a `/log` endpoint, and passing
  contract tests.
- *What I revised/checked:* Confirmed the tests stayed deterministic without a
  real API key and that `/appeal` remained deferred to a later milestone.

**3. Second signal + scoring (Milestone 4).**
- *Direction to AI:* Implement stylometric scoring and a weighted combined
  confidence.
- *What it produced:* Pure-Python stylometric features, `combine_scores`, an
  updated `/submit` response, and tests.
- *What I revised/checked:* Checked that the score semantics stayed consistent —
  higher means more AI-like, lower means more human-like, and the uncertain band
  stayed wide.

**4. Production layer (Milestone 5).**
- *Direction to AI:* Implement the final transparency labels, `/appeal`, rate
  limiting, complete audit entries, and tests.
- *What it produced:* Final label mapping, the `/appeal` workflow, Flask-Limiter
  rate limiting, full audit fields, and tests.
- *What I revised/checked:* Verified the exact label text, the appeal status
  transition to `under_review`, and that rate-limit state was isolated between
  tests.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

`.env` is optional: without `GROQ_API_KEY` the LLM signal uses the `0.5`
fallback and the app still runs. Add a real key to `.env` for live LLM scores.

## Running

```bash
python app.py
```

The server listens on `http://localhost:5000`. See
[docs/curl_examples.md](docs/curl_examples.md) for ready-to-run requests.

## Testing

```bash
pytest
```

**Current result:** **32 passed, 0 skipped.** Tests are deterministic without a
real API key (the LLM signal falls back to `0.5`).
