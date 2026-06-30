# Walkthrough Script (2–3 minutes)

A short script/checklist for the final demo video. Aim for ~2–3 minutes. Have a
terminal ready with the virtualenv activated.

> Tip: if you want live LLM scores on camera, put a real `GROQ_API_KEY` in `.env`
> before recording. Otherwise the LLM signal uses the deterministic `0.5`
> fallback and the variation comes from the stylometric signal — that's fine to
> demo, just say so.

---

## 1. Project intro (~20s)

> "Provenance Guard is a Flask backend that gives creative platforms attribution
> context for submitted writing. It runs text through two detection signals,
> returns a confidence score and a transparency label, logs every decision, and
> lets creators appeal. It does **not** claim perfect AI detection."

## 2. Architecture (~25s)

Briefly explain the two flows:

- **`POST /submit`:** validate input → generate a `content_id` → run the Groq
  LLM signal and the stylometric signal → combine them into one confidence
  (`0.6 * llm + 0.4 * stylometric`) → map to an attribution and transparency
  label → store the decision → write an audit entry → return JSON.
- **`POST /appeal`:** validate input → look up the content → set status to
  `under_review` → write an appeal audit entry → return confirmation. No
  automated reclassification.

Mention the diagram lives in `planning.md`.

## 3. Demo steps (~60s)

Run these live (commands are in `docs/curl_examples.md`):

1. Start the server: `python app.py`
2. **Submit** a piece of text:
   ```bash
   curl -s -X POST http://localhost:5000/submit \
     -H "Content-Type: application/json" \
     -d '{"text": "Artificial intelligence represents a transformative paradigm shift in modern society. It is important to note that while the benefits of AI are numerous, it is equally essential to consider the ethical implications.", "creator_id": "demo-user"}' | python -m json.tool
   ```
   Point out **`attribution`**, **`confidence`**, the **`signals`** (both
   `llm_score` and `stylometric_score`), and the final **`label`**. Copy the
   `content_id`.
3. **Appeal** that decision (paste the `content_id`):
   ```bash
   curl -s -X POST http://localhost:5000/appeal \
     -H "Content-Type: application/json" \
     -d '{"content_id": "PASTE_CONTENT_ID_HERE", "creator_reasoning": "I wrote this myself; it reads formally on purpose."}' | python -m json.tool
   ```
   Show the response status is **`under_review`**.
4. **Log:**
   ```bash
   curl -s http://localhost:5000/log | python -m json.tool
   ```
   Show both a **submission** entry and an **appeal** entry, with their fields.
5. *(Optional)* **Rate limit:** run the 12-request loop from
   `docs/curl_examples.md` and show the first 10 return `200`, then `429`.

## 4. Design decisions (~25s)

- **Two signals instead of one** — the LLM gives broad semantic judgment; the
  stylometric signal is a deterministic, free second opinion that doesn't share
  the LLM's failure modes.
- **Wide uncertain band (0.25–0.75)** — false positives against human creators
  are worse than false negatives, so borderline cases are not labeled
  confidently.
- **Final labels are careful and non-accusatory** — every label says the result
  is automated and "may not be perfect."
- **Appeals exist because AI detection can be wrong** — creators get a path to
  contest a decision, and it's recorded in the audit log.

## 5. Limitations (~20s)

> "It's a two-signal heuristic, not a production-grade detector. Very short text
> tends to score uncertain, poetry and intentionally repetitive writing can look
> AI-like, formal academic or non-native English writing can score higher, and
> lightly edited AI text can land in the uncertain band."

---

## Video recording checklist

Before recording:

- [ ] Run `pytest` and confirm **32 passed, 0 skipped**.
- [ ] Start the app with `python app.py`.
- [ ] Run one `POST /submit` curl.
- [ ] Copy the returned `content_id`.
- [ ] Run the `POST /appeal` curl with that `content_id`.
- [ ] Run the `GET /log` curl and confirm a submission + an appeal entry appear.
- [ ] (Optional) Run the 12-request rate-limit loop and show the `429`s.
- [ ] Keep `README.md` open to show the label variants and the audit/score
      evidence on camera.

---

### Closing (optional)

> "Tests pass — 32 of them — and all of this is deterministic without a live API
> key thanks to the safe LLM fallback. Thanks for watching."
