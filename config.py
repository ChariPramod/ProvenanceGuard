"""Configuration for Provenance Guard.

Loads environment variables (via python-dotenv) and exposes them as simple
module-level settings. Kept deliberately small for the scaffold; expand as
milestones require.
"""

import os

from dotenv import load_dotenv

load_dotenv()

# --- Groq / LLM signal (Milestone 3) ---------------------------------------
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = "llama-3.3-70b-versatile"

# --- Flask -----------------------------------------------------------------
FLASK_ENV = os.getenv("FLASK_ENV", "development")
DEBUG = FLASK_ENV == "development"

# --- Storage (Milestone 3) -------------------------------------------------
AUDIT_LOG_PATH = os.getenv("AUDIT_LOG_PATH", "audit_log.json")
CONTENT_STORE_PATH = os.getenv("CONTENT_STORE_PATH", "content_store.json")

# --- Rate limiting (Milestone 5) -------------------------------------------
# Applied to POST /submit only, keyed per client IP. memory:// is fine for local
# development / a single process; use a shared backend (e.g. Redis) for prod.
SUBMIT_RATE_LIMIT = os.getenv("SUBMIT_RATE_LIMIT", "10 per minute;100 per day")
RATE_LIMIT_STORAGE_URI = os.getenv("RATE_LIMIT_STORAGE_URI", "memory://")
