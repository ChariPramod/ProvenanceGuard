# Milestone Checklist

A working checklist for Milestones 1-6. Check items off as evidence is produced.
See [planning.md](../planning.md) for the architecture and AI tool plan.

---

## Milestone 1 — Understand system and architecture

**Goal:** Understand the system and commit to an architecture.

**Files touched:** `planning.md`

**Completion evidence:**

- [x] planning.md architecture narrative (submission + appeal flows)
- [x] Architecture diagram (ASCII)
- [x] Two chosen detection signals documented
- [x] API surface defined (`/submit`, `/appeal`, `/log`, `/health`)

**Common mistake to avoid:** Jumping into code before the flows and signal
choices are written down — the diagram is the contract for everything else.

---

## Milestone 2 — Write detailed spec before code

**Goal:** Turn the architecture into a detailed, reviewable spec.

**Files touched:** `planning.md`, `README.md`

**Completion evidence:**

- [x] planning.md answers the five required questions (problem, signals,
      scoring, labels, edge cases / appeals)
- [x] Architecture section complete
- [x] AI Tool Plan section complete (Milestones 3-5 prompt plans)
- [x] Label variants written **exactly** (3 variants, byte-for-byte)

**Common mistake to avoid:** Paraphrasing the transparency labels. The exact
strings must match across planning.md, README.md, and `labels.py`.

---

## Milestone 3 — Build submit endpoint and first signal

**Goal:** Stand up the app with a real submission path and the first signal.

**Files touched:** `app.py`, `routes.py`, `llm_signal.py`, `audit_log.py`

**Completion evidence:**

- [x] Flask app runs (`python app.py`)
- [x] `POST /submit` returns JSON
- [x] `content_id` exists in the response
- [x] First signal (Groq LLM) runs
- [x] Audit log starts recording entries
- [x] `GET /log` works and returns structured entries

**Common mistake to avoid:** Letting an LLM API error crash the request. Handle
failures and missing `GROQ_API_KEY` gracefully so `/submit` still returns a
well-formed response.

---

## Milestone 4 — Add second signal and scoring

**Goal:** Add the stylometric signal and combine both into one score.

**Files touched:** `stylometric_signal.py`, `scoring.py`

**Completion evidence:**

- [x] Second signal (stylometric) runs — `score_with_stylometrics` in
      `stylometric_signal.py`, covered by `tests/test_stylometric.py`.
- [x] Combined score works (weighted combination) — `combine_scores` in
      `scoring.py` (`0.6 * llm + 0.4 * stylometric`), covered by
      `tests/test_scoring.py`.
- [x] All four test inputs from `tests/fixtures/sample_inputs.json` tried —
      stylometric scores span ~0.25–0.45 across the fixtures; a uniform AI-like
      paragraph scores ~0.9 and a casual paragraph ~0.2.
- [x] Audit log records **both** signal scores — `llm_score` and
      `stylometric_score` are written per submission (see
      `test_submit_audit_records_both_scores`).

**Common mistake to avoid:** Hard-coding scores or weights inconsistently.
Reuse the constants in `scoring.py` (`LLM_WEIGHT`, `STYLOMETRIC_WEIGHT`,
thresholds) so the README, planning.md, and code agree.

---

## Milestone 5 — Add production layer

**Goal:** Add labels, the appeal workflow, rate limiting, and full audit fields.

**Files touched:** `labels.py`, `routes.py`, `audit_log.py`, rate limiting

**Completion evidence:**

- [x] All three labels reachable (AI, human, uncertain) —
      `label_for_attribution` in `labels.py`, covered by `tests/test_labels.py`;
      `/submit` returns the final label (no "placeholder").
- [x] Appeal sets status to `under_review` — `POST /appeal` in `routes.py`,
      covered by `test_appeal_success_flow` / `test_appeal_updates_content_status`
      (404 on unknown id, 400 on empty reasoning).
- [x] Rate limit returns `429` after the configured limit — Flask-Limiter on
      `/submit` (10/min;100/day per IP), covered by `test_submit_is_rate_limited`;
      `/health` and `/log` stay unlimited.
- [x] Audit log captures submission **and** appeal entries — both `event_type`s
      verified via `GET /log` in tests. (Paste ≥3 real entries into the README
      during Milestone 6.)

**Common mistake to avoid:** Forgetting to persist the original decision, so an
appeal has nothing to look up. `save_content_decision` must run during
`/submit` before any appeal can reference it.

---

## Milestone 6 — Document and walkthrough

**Goal:** Finish documentation and record a walkthrough.

**Files touched:** `README.md`, `docs/curl_examples.md`,
`docs/walkthrough_script.md`, `scripts/generate_evidence.py`

**Completion evidence:**

- [x] README completed (all placeholder sections filled; no stray TODOs).
- [x] Example scores included — two submissions with different confidence
      (`0.46` formal vs `0.40` casual), real local output via
      `scripts/generate_evidence.py`.
- [x] Label variants typed out exactly — matched byte-for-byte against
      `labels.py` (and `planning.md`).
- [x] Known limitations written — each tied to one or both signals.
- [x] AI usage written — four milestone-by-milestone examples.
- [x] Spec reflection written — one "spec helped" + one divergence.
- [x] Audit log evidence — 3 real structured entries (2 submissions + 1 appeal).
- [x] Rate-limit evidence — real `200×10` then `429` loop output.
- [ ] Walkthrough recorded — **manual:** record the video using
      `docs/walkthrough_script.md`.

**Common mistake to avoid:** Leaving TODO placeholders in the README. Every
"TODO (Milestone 6)" must be replaced with real evidence before submission.
