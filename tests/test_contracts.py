"""Endpoint contract tests.

All endpoints are live as of Milestone 5: ``/health``, ``/submit`` (rate-limited,
final labels), ``/appeal``, and ``/log``.

Groq is not configured in tests (see ``conftest.py``), so the LLM signal returns
a deterministic neutral fallback (score 0.5 -> attribution "uncertain"). No real
API key is needed. The shared rate limiter is reset before every test by an
autouse fixture in ``conftest.py``.
"""

import pytest

from provenance_guard import create_app
from provenance_guard.detection.labels import (
    LABEL_HIGH_CONFIDENCE_AI,
    LABEL_HIGH_CONFIDENCE_HUMAN,
    LABEL_UNCERTAIN,
)

_FINAL_LABELS = {
    LABEL_HIGH_CONFIDENCE_AI,
    LABEL_HIGH_CONFIDENCE_HUMAN,
    LABEL_UNCERTAIN,
}


@pytest.fixture
def client():
    app = create_app()
    app.config.update(TESTING=True)
    return app.test_client()


def test_health_endpoint_works(client):
    """/health should return 200 and {"status": "ok"}."""
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json() == {"status": "ok"}


# --- POST /submit validation (Milestone 3) ---------------------------------


def test_submit_rejects_non_json(client):
    """A non-JSON body should be rejected with 400."""
    resp = client.post("/submit", data="not json", content_type="text/plain")
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Invalid request"


def test_submit_rejects_missing_text(client):
    """Missing 'text' should be rejected with 400."""
    resp = client.post("/submit", json={"creator_id": "creator-123"})
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_submit_rejects_missing_creator_id(client):
    """Missing 'creator_id' should be rejected with 400."""
    resp = client.post("/submit", json={"text": "some text to analyze"})
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_submit_rejects_empty_text(client):
    """Empty 'text' should be rejected with 400."""
    resp = client.post("/submit", json={"text": "", "creator_id": "creator-123"})
    assert resp.status_code == 400
    assert "details" in resp.get_json()


# --- POST /submit happy path (Milestone 4) ---------------------------------


def test_submit_contract(client):
    """A valid /submit returns the Milestone 4 two-signal decision payload."""
    resp = client.post(
        "/submit",
        json={"text": "some text to analyze", "creator_id": "creator-123"},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert "content_id" in body
    assert body["attribution"] in {"likely_ai", "likely_human", "uncertain"}
    assert 0.0 <= body["confidence"] <= 1.0

    # Milestone 5: the response carries a final transparency label, not a
    # placeholder.
    assert body["label"] in _FINAL_LABELS
    assert "placeholder" not in body["label"].lower()

    # Milestone 4: both signals run; stylometric_score is now a real float.
    llm_score = body["signals"]["llm_score"]
    stylometric_score = body["signals"]["stylometric_score"]
    assert isinstance(llm_score, (int, float))
    assert isinstance(stylometric_score, float)

    # confidence is the weighted combined score, not just the LLM score.
    expected = round(0.6 * llm_score + 0.4 * stylometric_score, 4)
    assert body["confidence"] == pytest.approx(expected, abs=1e-4)

    # Both explanations are present and the stylometric one is no longer a stub.
    assert body["explanations"]["llm"]
    assert body["explanations"]["stylometric"]
    assert body["explanations"]["stylometric"] != "Not implemented until Milestone 4."


def test_submit_audit_records_both_scores(client):
    """The audit entry records both individual signal scores."""
    client.post(
        "/submit",
        json={"text": "some text to analyze", "creator_id": "creator-123"},
    )
    entries = client.get("/log").get_json()["entries"]
    assert entries, "expected at least one audit entry"
    latest = entries[0]
    assert "llm_score" in latest
    assert isinstance(latest["stylometric_score"], float)


# --- GET /log (Milestone 3) ------------------------------------------------


def test_log_returns_entry_after_submit(client):
    """After a valid submit, GET /log returns at least one structured entry."""
    submit = client.post(
        "/submit",
        json={"text": "some text to analyze", "creator_id": "creator-123"},
    )
    content_id = submit.get_json()["content_id"]

    resp = client.get("/log")
    assert resp.status_code == 200
    entries = resp.get_json()["entries"]
    assert len(entries) >= 1
    assert entries[0]["event_type"] == "submission"
    assert entries[0]["content_id"] == content_id


# --- POST /appeal (Milestone 5) --------------------------------------------


def _submit(client, text="some text to analyze", creator_id="creator-123"):
    """Helper: submit content and return its content_id."""
    resp = client.post("/submit", json={"text": text, "creator_id": creator_id})
    assert resp.status_code == 200
    return resp.get_json()["content_id"]


def test_appeal_rejects_non_json(client):
    """A non-JSON appeal body should be rejected with 400."""
    resp = client.post("/appeal", data="not json", content_type="text/plain")
    assert resp.status_code == 400
    assert resp.get_json()["error"] == "Invalid request"


def test_appeal_rejects_missing_content_id(client):
    """Missing content_id should be rejected with 400."""
    resp = client.post("/appeal", json={"creator_reasoning": "I wrote this."})
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_appeal_rejects_missing_creator_reasoning(client):
    """Missing creator_reasoning should be rejected with 400."""
    resp = client.post("/appeal", json={"content_id": "some-uuid"})
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_appeal_rejects_empty_creator_reasoning(client):
    """Empty creator_reasoning should be rejected with 400."""
    resp = client.post(
        "/appeal", json={"content_id": "some-uuid", "creator_reasoning": "   "}
    )
    assert resp.status_code == 400
    assert "details" in resp.get_json()


def test_appeal_unknown_content_returns_404(client):
    """Appealing a content_id that does not exist returns 404."""
    resp = client.post(
        "/appeal",
        json={
            "content_id": "00000000-0000-0000-0000-000000000000",
            "creator_reasoning": "I wrote this myself.",
        },
    )
    assert resp.status_code == 404
    assert resp.get_json()["error"] == "Content not found"


def test_appeal_success_flow(client):
    """A valid appeal moves the content to under_review and logs the event."""
    content_id = _submit(client)
    reasoning = (
        "I wrote this myself from personal experience. My writing may appear "
        "formal because English is not my first language."
    )

    resp = client.post(
        "/appeal",
        json={"content_id": content_id, "creator_reasoning": reasoning},
    )
    assert resp.status_code == 200
    body = resp.get_json()
    assert body["content_id"] == content_id
    assert body["status"] == "under_review"
    assert body["message"] == "Appeal received and queued for review."

    # An appeal event is recorded in the audit log, carrying the reasoning.
    entries = client.get("/log").get_json()["entries"]
    appeal_entries = [e for e in entries if e["event_type"] == "appeal"]
    assert appeal_entries, "expected at least one appeal audit entry"
    appeal_entry = appeal_entries[0]
    assert appeal_entry["content_id"] == content_id
    assert appeal_entry["appeal_reasoning"] == reasoning
    assert appeal_entry["status"] == "under_review"


def test_appeal_updates_content_status(client):
    """After an appeal, the stored content record is under_review."""
    from provenance_guard.storage.content_store import get_content_decision

    content_id = _submit(client)
    client.post(
        "/appeal",
        json={"content_id": content_id, "creator_reasoning": "I wrote this myself."},
    )

    record = get_content_decision(content_id)
    assert record is not None
    assert record["status"] == "under_review"
    assert record["appeal_reasoning"] == "I wrote this myself."


# --- Rate limiting (Milestone 5) -------------------------------------------


def test_submit_is_rate_limited(client):
    """The 11th /submit within the window returns 429 (limit is 10/min)."""
    payload = {
        "text": "This is a test submission for rate limit testing purposes only.",
        "creator_id": "ratelimit-test",
    }
    codes = [client.post("/submit", json=payload).status_code for _ in range(11)]
    assert codes[:10] == [200] * 10
    assert codes[10] == 429


def test_health_and_log_are_not_rate_limited(client):
    """/health and /log are never rate-limited even under heavy use."""
    health_codes = [client.get("/health").status_code for _ in range(15)]
    log_codes = [client.get("/log").status_code for _ in range(15)]
    assert set(health_codes) == {200}
    assert set(log_codes) == {200}
