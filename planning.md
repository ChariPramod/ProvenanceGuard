# Provenance Guard Planning

## Problem Understanding

Creative-sharing platforms increasingly receive writing that may be partly or
fully AI-generated. Treating an AI detector as a perfect judge is harmful:
false positives wrongly accuse human creators, and false negatives create a
false sense of certainty. Provenance Guard takes a more honest stance. It
accepts submitted text, runs it through more than one detection signal,
produces a confidence score *with an explicit uncertain band*, and returns a
plain-language transparency label that communicates context rather than a
verdict. Every decision is stored and audit-logged, and creators can appeal a
result they disagree with. The system is intentionally biased toward caution so
that human writers are not casually labeled as AI.

## Milestone Map

| Milestone | Goal                                   | Main Files                                        |
| --------- | -------------------------------------- | ------------------------------------------------- |
| 1         | Understand system and architecture     | planning.md                                       |
| 2         | Write detailed spec before code        | planning.md, README.md                            |
| 3         | Build submit endpoint and first signal | app.py, routes.py, llm_signal.py, audit_log.py    |
| 4         | Add second signal and scoring          | stylometric_signal.py, scoring.py                 |
| 5         | Add production layer                   | labels.py, routes.py, audit_log.py, rate limiting |
| 6         | Document and walkthrough               | README.md, docs/curl_examples.md                  |

## Architecture Narrative

### Submission flow

A creator submits text and `creator_id` to `POST /submit`. The API validates
the request, creates a `content_id`, sends the text through the LLM signal and
the stylometric signal, combines the signal scores into a confidence score,
maps the confidence to an attribution and label text, stores the decision,
writes a structured audit log entry, and returns JSON.

### Appeal flow

A creator submits `content_id` and `creator_reasoning` to `POST /appeal`. The
API looks up the original content, updates status to `under_review`, logs the
appeal alongside the original decision, and returns a confirmation.

## Architecture

Submission flow:

```
Client
  |
  | raw text + creator_id
  v
POST /submit
  |
  | validated request
  v
Request Validator
  |
  | text
  v
+---------------------------------------------+
| Detection Pipeline                          |
|                                             |
|        v                       v            |
|  Groq LLM Signal        Stylometric Signal  |
|                                             |
|  llm_score              stylometric_score   |
+---------------------------------------------+
            |
            v
    Confidence Scoring
            |
            | combined_score + attribution
            v
    Transparency Label Generator
            |
            | label text + status
            v
    Audit Log / Content Store
            |
            | content_id + decision record
            v
    JSON Response
```

Appeal flow:

```
Client
  |
  | content_id + creator_reasoning
  v
POST /appeal
  |
  | lookup content_id
  v
Content Store
  |
  | original decision + new reasoning
  v
Update Status to under_review
  |
  | appeal event
  v
Audit Log
  |
  | confirmation
  v
JSON Response
```

## Detection Signals

### Signal 1: Groq LLM classifier

- Measures holistic semantic and stylistic likelihood of AI generation.
- Output: float from 0.0 to 1.0.
- Higher means more likely AI-generated.
- **Strengths:** Captures broad semantic and stylistic cues (hedging, uniform
  structure, generic phrasing) that are hard to encode as rules. Works across
  many genres without per-genre tuning.
- **Blind spots:** Non-deterministic and can vary run to run; unreliable on very
  short text; may carry model bias against formal, academic, or non-native
  English writing; depends on an external paid API.

**Implementation plan:**

- Function: `score_with_llm(text: str) -> dict`.
- Expected return shape:

  ```json
  {
    "score": 0.0,
    "reasoning": "short explanation",
    "raw_label": "ai | human | uncertain"
  }
  ```

- The prompt should instruct the model to **return JSON only** (no prose, no
  markdown fences) so the response can be parsed reliably.
- The `score` must be normalized so that **1.0 means AI-like** and
  **0.0 means human-like** — same axis as every other score in the pipeline.
- **Failure handling:** if Groq fails (network error, bad/missing API key,
  unparseable response), the function returns a neutral fallback `score = 0.5`
  with `reasoning` explaining the API failure, so `/submit` never crashes on an
  LLM outage.

### Signal 2: Stylometric heuristics

- Measures sentence length variance, vocabulary diversity, punctuation density,
  repetition, and average sentence length.
- Output: float from 0.0 to 1.0.
- Higher means more AI-like.
- **Strengths:** Fully deterministic, transparent, fast, free, and explainable;
  gives a second opinion that does not depend on the LLM and cannot be swayed by
  the same failure modes.
- **Blind spots:** Easily defeated by lightly edited AI text; penalizes
  intentionally repetitive or highly formal human writing; needs a minimum
  amount of text before the features stabilize.

**Implementation plan:**

- Function: `score_with_stylometrics(text: str) -> dict`.
- Expected return shape:

  ```json
  {
    "score": 0.0,
    "features": {
      "sentence_count": 0,
      "avg_sentence_length": 0.0,
      "sentence_length_variance": 0.0,
      "type_token_ratio": 0.0,
      "punctuation_density": 0.0,
      "repetition_ratio": 0.0
    },
    "reasoning": "short explanation"
  }
  ```

- Initial heuristic logic (plain English; all push toward the same 0.0–1.0 axis
  where higher = more AI-like):
  - Very low sentence length variance should **increase** the AI-like score
    (machine text tends to be uniform).
  - Very low vocabulary diversity (low type-token ratio) should **increase** the
    AI-like score.
  - Very repetitive wording should **increase** the AI-like score.
  - Extremely short text should push the stylometric score **toward 0.5**,
    because the signal is too weak to commit either way.
  - High punctuation variation and uneven sentence lengths should push the score
    **lower** (more human-like).

## Score Semantics

All scores in the pipeline live on the same 0.0–1.0 axis, so they can be
combined and compared directly:

- `llm_score` ranges from 0.0 to 1.0.
- `stylometric_score` ranges from 0.0 to 1.0.
- `combined_score` ranges from 0.0 to 1.0.
- **Higher means more AI-like.**
- **Lower means more human-like.**
- The API field may be called `confidence` for grading simplicity, but
  internally it represents **AI-likelihood confidence** — not a generic
  "how sure are we" number. The README must spell this interpretation out so a
  grader does not misread a high `confidence` as "confidently human."
- Uncertain results happen when the score falls in the middle band (see the
  thresholds below).

> A score near 1.0 means the system is confident the text is AI-like. A score
> near 0.0 means the system is confident the text is human-like. A score near
> 0.5 means the system is not confident either way.

## Confidence and Attribution Plan

Initial thresholds:

```
combined_score >= 0.75  ->  attribution = likely_ai
combined_score <= 0.25  ->  attribution = likely_human
otherwise               ->  attribution = uncertain
```

The uncertain zone (0.25 < score < 0.75) is intentionally **wide** because
false positives against human creators are more harmful than false negatives.
It is better to say "we are not sure" than to wrongly tell a human writer their
work looks machine-generated.

Justification for these thresholds:

- The uncertain band is intentionally wide.
- The system should avoid accusing human writers unless the signal is strong.
- False positives are worse than false negatives in this product context — a
  wrongly accused human creator is a worse outcome than a missed AI piece.
- Borderline cases should receive the `uncertain` label rather than being forced
  to one side.

Initial combination plan:

```
combined_score = 0.6 * llm_score + 0.4 * stylometric_score
```

The LLM signal gets slightly more weight because it captures broader semantic
signals, but the stylometric signal keeps the system from relying on only one
detector — if the LLM is having a bad run, the deterministic signal still pulls
the result toward reality.

### combine_scores output shape

The future `combine_scores` function should return:

```json
{
  "combined_score": 0.0,
  "attribution": "likely_ai | likely_human | uncertain",
  "confidence": 0.0,
  "weights": {
    "llm": 0.6,
    "stylometric": 0.4
  }
}
```

For this project, `confidence` can equal `combined_score` because the grading
contract expects a `confidence` number. The README must explain that this number
is interpreted as **AI-likelihood** (higher = more AI-like), not generic
certainty.

> **Consistency note (reconcile in Milestone 4):** `scoring.py` currently
> documents `combine_scores` returning `{confidence, attribution}`. When the
> function is implemented, update its docstring/return to match this richer
> shape (`combined_score`, `attribution`, `confidence`, `weights`). The
> threshold and weight constants (`LIKELY_AI_THRESHOLD = 0.75`,
> `LIKELY_HUMAN_THRESHOLD = 0.25`, `LLM_WEIGHT = 0.6`, `STYLOMETRIC_WEIGHT = 0.4`)
> already match this plan.

## Transparency Label Design

| Result Type           | Exact Label Text                                                                                                                                   |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------- |
| High-confidence AI    | "This work shows strong signs of being AI-generated. This label is based on automated analysis and may not be perfect."                            |
| High-confidence human | "This work shows strong signs of being human-written. This label is based on automated analysis and may not be perfect."                           |
| Uncertain             | "We could not confidently determine whether this work was human-written or AI-generated. No final attribution should be assumed from this result." |

## Appeals Workflow

- **Who can appeal:** The creator who submitted the content.
- **Required fields:** `content_id` and `creator_reasoning`.
- **System action:** Update the content's status to `under_review`.
- **Audit action:** Log the appeal with timestamp, `content_id`, original
  attribution, original confidence, and `creator_reasoning`.
- **Reviewer view:** Original text metadata, both signal scores, the label, the
  confidence, and the appeal reasoning.

**Request handling rules:**

- If `content_id` does not exist in the content store, return **HTTP 404**.
- If `creator_reasoning` is missing or empty, return **HTTP 400**.
- On success, update the content's status to `under_review`.
- Write an appeal event to the audit log.
- Return the updated status.

## API Contract

### POST /submit

Request:

```json
{
  "text": "string",
  "creator_id": "string"
}
```

Response:

```json
{
  "content_id": "uuid",
  "creator_id": "string",
  "attribution": "likely_ai | likely_human | uncertain",
  "confidence": 0.82,
  "label": "string",
  "status": "classified",
  "signals": {
    "llm_score": 0.81,
    "stylometric_score": 0.83
  },
  "explanations": {
    "llm": "short reason",
    "stylometric": "short reason"
  }
}
```

Validation rules:

- `text` is required.
- `creator_id` is required.
- `text` must be a non-empty string.
- `creator_id` must be a non-empty string.
- Return HTTP 400 for invalid input.

> **Consistency note (reconcile in Milestone 3):** `schemas.py` `SUBMIT_RESPONSE`
> does not yet include the `explanations` block. Add it when the submit response
> is built so the schema reference matches this contract.

### POST /appeal

Request:

```json
{
  "content_id": "uuid",
  "creator_reasoning": "string"
}
```

Response:

```json
{
  "content_id": "uuid",
  "status": "under_review",
  "message": "Appeal received and queued for review."
}
```

### GET /log

Response:

```json
{
  "entries": []
}
```

### GET /health

Response:

```json
{
  "status": "ok"
}
```

## Audit Log Schema

The audit log is an append-only, structured record of every decision and appeal.
It exists for accountability and as grader-visible evidence via `GET /log`. Each
event is one entry with an `event_type` discriminator.

Submission log entry:

```json
{
  "event_type": "submission",
  "content_id": "uuid",
  "creator_id": "string",
  "timestamp": "ISO-8601 UTC timestamp",
  "attribution": "likely_ai | likely_human | uncertain",
  "confidence": 0.0,
  "llm_score": 0.0,
  "stylometric_score": 0.0,
  "label": "string",
  "status": "classified"
}
```

Appeal log entry:

```json
{
  "event_type": "appeal",
  "content_id": "uuid",
  "creator_id": "string",
  "timestamp": "ISO-8601 UTC timestamp",
  "original_attribution": "likely_ai | likely_human | uncertain",
  "original_confidence": 0.0,
  "appeal_reasoning": "string",
  "status": "under_review"
}
```

The appeal entry's `creator_id` comes from the **looked-up content record**, not
from the appeal request body — the appeal request only carries `content_id` and
`creator_reasoning`.

JSON file storage is acceptable for this project because the grading requirement
is **visibility and structure**, not production-scale persistence.

## Content Store Schema

Content records are stored **separately from the audit log**. The audit log is an
append-only event stream; the content store is the current, mutable record for
each `content_id` (it is what an appeal looks up and updates).

Content record shape:

```json
{
  "content_id": "uuid",
  "creator_id": "string",
  "text": "submitted text",
  "attribution": "likely_ai | likely_human | uncertain",
  "confidence": 0.0,
  "signals": {
    "llm_score": 0.0,
    "stylometric_score": 0.0
  },
  "label": "string",
  "status": "classified | under_review",
  "appeal_reasoning": null,
  "created_at": "ISO timestamp",
  "updated_at": "ISO timestamp"
}
```

## Rate Limiting

Planned rate limit for `POST /submit`:

```
POST /submit: 10 per minute and 100 per day per client IP
```

Justification:

- A normal creator is unlikely to submit more than 10 pieces per minute.
- 100 per day is enough for testing and realistic use.
- The minute limit blocks scripts from flooding the endpoint.
- The day limit prevents sustained abuse.

Use **Flask-Limiter** with `memory://` storage for local development. (A shared
backend such as Redis would be needed for multi-process production, but
`memory://` is sufficient for this project's grading and single-process run.)

## Anticipated Edge Cases

1. **Very short text** may not contain enough signal for either detector to be
   meaningful.
2. **Poetry** may look AI-like because of repetition and unusual punctuation.
3. **Formal academic human writing** may appear polished and generic and trend
   toward the AI side.
4. **Non-native English writing** may be misread as AI-like because it can be
   structured or formal in ways the signals associate with generated text.
5. **Lightly edited AI output** may appear human enough to land in the uncertain
   range.

## AI Tool Plan

### Milestone 3 AI Prompt Plan

**Inputs to provide:**

- Detection Signals section
- API Contract section
- Architecture diagram

**Ask AI to generate:**

- Flask app skeleton
- `POST /submit` route
- First signal function stub or Groq function
- Basic structured audit log

**Verification:**

- Run the app
- Send a curl request to `/submit`
- Confirm `content_id`, `attribution`, `confidence`, and `label` exist
- Confirm `/log` returns structured entries

### Milestone 4 AI Prompt Plan

**Inputs to provide:**

- Detection Signals section
- Confidence and Attribution Plan
- Architecture diagram

**Ask AI to generate:**

- Stylometric signal function
- Scoring function
- Tests for score variation

**Verification:**

- Test clearly AI, clearly human, and borderline examples
- Print both individual signal scores
- Confirm labels vary across thresholds

### Milestone 5 AI Prompt Plan

**Inputs to provide:**

- Transparency Label Design
- Appeals Workflow
- API Contract
- Architecture diagram

**Ask AI to generate:**

- Label mapping function
- `POST /appeal` endpoint
- Rate limiting setup
- Complete audit log fields

**Verification:**

- All three labels are reachable
- Appeal updates status to `under_review`
- Rate limit returns `429` after the configured limit
- `GET /log` includes at least 3 structured entries

## Milestone 3 Build Checklist

- [ ] Implement `/submit` validation.
- [ ] Generate `content_id` with `uuid4`.
- [ ] Implement Groq LLM signal or safe placeholder fallback.
- [ ] Return attribution, confidence, label, and signal score.
- [ ] Write submission event to audit log.
- [ ] Save content decision.
- [ ] Implement `GET /log`.
- [ ] Test with curl.
- [ ] Capture at least one log entry for README evidence.

## Milestone 4 Build Checklist

- [ ] Implement stylometric signal.
- [ ] Implement `combine_scores`.
- [ ] Update `/submit` to use both scores.
- [ ] Update audit log with both scores.
- [ ] Test four fixture inputs.
- [ ] Confirm score variation.

## Milestone 5 Build Checklist

- [ ] Implement `label_for_attribution`.
- [ ] Implement `/appeal`.
- [ ] Add rate limiting.
- [ ] Confirm `429` response after limit.
- [ ] Confirm all three labels are reachable.
- [ ] Confirm appeal appears in `GET /log`.

## Stretch Feature Parking Lot

- Ensemble detection (more than two signals, weighted voting)
- Provenance certificate (signed, verifiable decision record)
- Analytics dashboard (aggregate attribution stats over time)
- Multi-modal support (images, audio, code)

> **Note:** Do not start stretch features until required features are complete
> and planning.md is updated.
