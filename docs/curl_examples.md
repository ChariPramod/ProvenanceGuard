# curl Examples

Example requests against a locally running server (`python app.py`), which
listens on port 5000 by default.

> All endpoints are live as of **Milestone 5**: `/health`, `/submit`
> (two signals, **final transparency label**, rate-limited), `/appeal`, and
> `/log`. `confidence` is the weighted combined score
> (`0.6 * llm_score + 0.4 * stylometric_score`).
>
> Without `GROQ_API_KEY`, `llm_score` is the neutral fallback `0.5`, but
> `stylometric_score` is still computed locally — so the combined `confidence`
> still varies with the text.
>
> To generate a full submission + appeal + rate-limit evidence run without curl,
> use the test-client helper: `python scripts/generate_evidence.py`.

## GET /health (live)

```bash
curl -s http://localhost:5000/health | python -m json.tool
```

Expected:

```json
{"status": "ok"}
```

## POST /submit (live — two signals, final label, rate-limited)

```bash
curl -s -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "The sun dipped below the horizon, painting the sky in amber and rose.", "creator_id": "test-user-1"}' | python -m json.tool
```

The response includes both `signals.llm_score` and `signals.stylometric_score`,
`confidence` (their weighted combination), and the **final transparency label**.
Save the returned `content_id` to appeal later. Example shape:

```json
{
  "content_id": "uuid",
  "creator_id": "test-user-1",
  "attribution": "likely_ai | likely_human | uncertain",
  "confidence": 0.66,
  "label": "We could not confidently determine whether this work was human-written or AI-generated. No final attribution should be assumed from this result.",
  "status": "classified",
  "signals": {
    "llm_score": 0.5,
    "stylometric_score": 0.9
  },
  "explanations": {
    "llm": "short reason",
    "stylometric": "short reason"
  }
}
```

## GET /log (live — Milestone 3)

```bash
curl -s http://localhost:5000/log | python -m json.tool
```

Limit the number of entries (newest first) with `?limit=N`:

```bash
curl -s "http://localhost:5000/log?limit=3" | python -m json.tool
```

## POST /submit — invalid request (returns HTTP 400)

```bash
curl -s -X POST http://localhost:5000/submit \
  -H "Content-Type: application/json" \
  -d '{"text": "", "creator_id": "test-user-1"}' | python -m json.tool
```

## POST /appeal (live — Milestone 5)

Replace `PASTE_CONTENT_ID_HERE` with the `content_id` returned by `/submit`.

```bash
curl -s -X POST http://localhost:5000/appeal \
  -H "Content-Type: application/json" \
  -d '{"content_id": "PASTE_CONTENT_ID_HERE", "creator_reasoning": "I wrote this myself from personal experience. My writing may appear formal because English is not my first language."}' | python -m json.tool
```

On success the content moves to `under_review`, an `appeal` event is written to
the audit log, and the response is:

```json
{
  "content_id": "PASTE_CONTENT_ID_HERE",
  "status": "under_review",
  "message": "Appeal received and queued for review."
}
```

An unknown `content_id` returns `404`; a missing/empty `creator_reasoning`
returns `400`.

## Rate limit test loop (live — Milestone 5)

`POST /submit` is limited to **10 per minute and 100 per day per client IP**.
Fire enough submissions in quick succession to trip the limiter:

```bash
for i in $(seq 1 12); do
  curl -s -o /dev/null -w "%{http_code}\n" -X POST http://localhost:5000/submit \
    -H "Content-Type: application/json" \
    -d '{"text": "This is a test submission for rate limit testing purposes only.", "creator_id": "ratelimit-test"}'
done
```

Expected: the first 10 usually return `200`, and requests after the limit return
`429`.
