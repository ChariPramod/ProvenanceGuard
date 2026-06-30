"""Application entry point for Provenance Guard.

This file intentionally stays minimal. All wiring lives in the
``provenance_guard`` package via ``create_app``.
"""

from provenance_guard import create_app

app = create_app()


if __name__ == "__main__":
    # TODO (Milestone 5): drive host/port/debug from config.py + .env.
    app.run(debug=True)
