"""Generate real local audit-log evidence for the README.

Runs the app via its test client against a set of candidate texts (clearly
AI-like, casual human-like, and borderline), prints each one's real /submit
response, and automatically picks the pair with the **largest confidence gap**
as the two README example submissions. It then appeals one of them and prints
the resulting GET /log output and a rate-limit status-code loop.

Evidence is written to dedicated files (``evidence_audit_log.json`` /
``evidence_content_store.json`` in the repo root by default) so it does not mix
with normal runtime data. Override with EVIDENCE_AUDIT_PATH / EVIDENCE_CONTENT_PATH.

Usage (from the project root, with the venv active):
    python scripts/generate_evidence.py

If GROQ_API_KEY is set, the LLM signal uses live Groq scores; otherwise it uses
the deterministic 0.5 fallback and score variation comes from the stylometric
signal. The script prints which mode was used.
"""

import json
import os
import sys

# Make the project root importable so ``import config`` works.
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

import config

# Point storage at dedicated evidence files (kept out of normal runtime data).
config.AUDIT_LOG_PATH = os.environ.get(
    "EVIDENCE_AUDIT_PATH", os.path.join(_ROOT, "evidence_audit_log.json")
)
config.CONTENT_STORE_PATH = os.environ.get(
    "EVIDENCE_CONTENT_PATH", os.path.join(_ROOT, "evidence_content_store.json")
)

# Start from clean evidence files so output is reproducible.
for path in (config.AUDIT_LOG_PATH, config.CONTENT_STORE_PATH):
    if os.path.exists(path):
        os.remove(path)

from provenance_guard import create_app  # noqa: E402  (after config tweaks)
from provenance_guard.extensions import limiter  # noqa: E402

# Candidate texts: (label, creator_id, category, text). The script submits all of
# them and picks the two with the largest confidence gap for the README.
CANDIDATES = [
    # --- Clearly AI-like ---
    (
        "AI ethics paragraph",
        "ai-ethics-author",
        "clearly_ai",
        "Artificial intelligence represents a transformative paradigm shift in "
        "modern society. It is important to note that while the benefits of AI are "
        "numerous, it is equally essential to consider the ethical implications. "
        "Furthermore, stakeholders across various sectors must collaborate to "
        "ensure responsible deployment.",
    ),
    (
        "Corporate productivity paragraph",
        "corp-author",
        "clearly_ai",
        "Our organization remains committed to fostering a culture of continuous "
        "improvement and operational excellence. By leveraging synergies across "
        "departments, we can optimize workflows and drive sustainable growth. It "
        "is essential that all team members align their objectives with our "
        "strategic vision to maximize value creation.",
    ),
    (
        "Uniform essay-style paragraph",
        "uniform-author",
        "clearly_ai",
        "The system processes the data efficiently. The system stores the data "
        "securely. The system reports the data clearly. The system protects the "
        "data fully. The system handles the data reliably. The system manages the "
        "data carefully and consistently.",
    ),
    # --- More human-like / casual ---
    (
        "Ramen complaint paragraph",
        "casual-author",
        "human_like",
        "ok so i finally tried that new ramen place downtown and honestly? "
        "underwhelming. the broth was fine but they put WAY too much sodium in it "
        "and i was thirsty for like three hours after. my friend got the spicy "
        "version and said it was better. probably won't go back unless someone "
        "drags me there",
    ),
    (
        "Messy text-message style",
        "texter-author",
        "human_like",
        "wait what?? no way he actually said that lol. ok ok hold on — i'm "
        "cracking up rn. so did you just leave or like... what happened next?? "
        "tell me everything, i need the full story, don't skip anything!!",
    ),
    (
        "Informal concert recap",
        "concert-author",
        "human_like",
        "saw them live last night and WOW. the opener was kinda meh ngl but once "
        "the main act came on the whole place just lost it. my ears are still "
        "ringing tbh. ran into jake there too, total surprise, hadn't seen him in "
        "like a year. best 40 bucks i've spent in ages honestly",
    ),
    (
        "Short personal anecdote",
        "anecdote-author",
        "human_like",
        "my grandma used to make this weird soup every sunday. nobody actually "
        "liked it but we all ate it anyway because, you know, grandma. now that "
        "she's gone i'd give anything for one more bowl of that terrible soup. "
        "funny how that works.",
    ),
    # --- Borderline ---
    (
        "Formal academic paragraph",
        "academic-author",
        "borderline",
        "The relationship between monetary policy and asset price inflation has "
        "been extensively studied in the literature. Central banks face a "
        "fundamental tension between their mandate for price stability and the "
        "unintended consequences of prolonged low interest rates on equity and "
        "real estate valuations.",
    ),
    (
        "Lightly edited AI paragraph",
        "edited-ai-author",
        "borderline",
        "I've been thinking a lot about remote work lately. There are genuine "
        "tradeoffs: flexibility and no commute on one side, isolation and blurred "
        "work-life boundaries on the other. Productivity really depends on the "
        "person, the role, and how the team communicates.",
    ),
]


def main() -> None:
    app = create_app()
    limiter.reset()
    client = app.test_client()

    mode = "LIVE Groq" if config.GROQ_API_KEY else "0.5 LLM fallback (no GROQ_API_KEY)"
    print(f"# LLM signal mode: {mode}\n")

    # Submit every candidate and record its real response.
    results = []
    print("# All candidate submissions")
    for label, creator_id, category, text in CANDIDATES:
        resp = client.post(
            "/submit", json={"text": text, "creator_id": creator_id}
        ).get_json()
        results.append((label, category, resp))
        print(
            f"  {label:34s} [{category:11s}] "
            f"attribution={resp['attribution']:13s} "
            f"confidence={resp['confidence']:.4f} "
            f"llm={resp['signals']['llm_score']} "
            f"stylometric={resp['signals']['stylometric_score']}"
        )

    # Pick the pair with the largest confidence gap as the README examples.
    lowest = min(results, key=lambda r: r[2]["confidence"])
    highest = max(results, key=lambda r: r[2]["confidence"])
    gap = round(highest[2]["confidence"] - lowest[2]["confidence"], 4)

    print("\n# Selected README example pair (largest confidence gap)")
    for tag, item in (("MORE HUMAN-LIKE", lowest), ("MORE AI-LIKE", highest)):
        label, category, resp = item
        print(
            f"  {tag:16s} {label} -> confidence={resp['confidence']:.4f} "
            f"(attribution={resp['attribution']}, "
            f"stylometric={resp['signals']['stylometric_score']})"
        )
    print(f"  GAP = {gap}")

    # Appeal the higher-confidence (more AI-like) example.
    appeal_target = highest[2]
    appeal_reasoning = (
        "I wrote this myself. It reads formally and uniformly because that is the "
        "register I was aiming for, not because it is machine-generated."
    )
    client.post(
        "/appeal",
        json={
            "content_id": appeal_target["content_id"],
            "creator_reasoning": appeal_reasoning,
        },
    )

    # Show the audit log filtered to just the two example submissions + the
    # appeal, so the README evidence is focused (the full log has all candidates).
    keep_ids = {lowest[2]["content_id"], highest[2]["content_id"]}
    full_log = client.get("/log").get_json()["entries"]
    focused = [e for e in full_log if e["content_id"] in keep_ids]
    print("\n# Focused audit log (two example submissions + appeal)")
    print(json.dumps({"entries": focused}, indent=2))

    # Rate-limit loop: 12 quick submissions; expect 200 x10 then 429.
    limiter.reset()
    print("\n# Rate-limit loop status codes (12 quick POST /submit)")
    for _ in range(12):
        code = client.post(
            "/submit",
            json={
                "text": "This is a test submission for rate limit testing purposes only.",
                "creator_id": "ratelimit-test",
            },
        ).status_code
        print(code)


if __name__ == "__main__":
    main()
