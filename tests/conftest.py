"""Shared pytest fixtures and path setup.

Ensures the project root (where ``config.py`` lives) is importable, and
redirects the audit-log and content-store files to per-test temp paths so tests
never touch real data and stay deterministic.
"""

import os
import sys

import pytest

# Make the project root importable so ``import config`` works no matter where
# pytest is invoked from.
_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PROJECT_ROOT not in sys.path:
    sys.path.insert(0, _PROJECT_ROOT)


@pytest.fixture(autouse=True)
def isolated_storage(tmp_path, monkeypatch):
    """Point storage paths at temp files for every test."""
    import config

    monkeypatch.setattr(config, "AUDIT_LOG_PATH", str(tmp_path / "audit_log.json"))
    monkeypatch.setattr(
        config, "CONTENT_STORE_PATH", str(tmp_path / "content_store.json")
    )
    # Ensure tests never depend on a real Groq key; the LLM signal falls back to
    # a deterministic neutral score of 0.5.
    monkeypatch.setattr(config, "GROQ_API_KEY", "")
    yield


def _safe_reset_limiter():
    """Reset limiter counters, ignoring the case where no app is bound yet.

    ``limiter.reset()`` asserts that storage exists, which is only true after an
    app has called ``init_app``. Tests that never build an app (e.g. pure label
    tests) have nothing to reset, so we swallow that case.
    """
    from provenance_guard.extensions import limiter

    try:
        limiter.reset()
    except Exception:
        pass


@pytest.fixture(autouse=True)
def reset_rate_limiter():
    """Reset the shared in-memory limiter counters around every test.

    The limiter is a module-level singleton with ``memory://`` storage shared
    across app instances, so without this reset, rate-limit counters would leak
    between tests and cause spurious 429s.
    """
    _safe_reset_limiter()
    yield
    _safe_reset_limiter()
