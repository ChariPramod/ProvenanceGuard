"""Provenance Guard application package.

Exposes the application factory ``create_app`` used by ``app.py`` and the tests.
"""

from flask import Flask

from .extensions import limiter


def create_app() -> Flask:
    """Create and configure the Flask application.

    Registers the routes blueprint and binds the rate limiter. The limiter only
    enforces limits on routes that opt in (``POST /submit``); ``/health`` and
    ``/log`` are not rate-limited.
    """
    app = Flask(__name__)

    limiter.init_app(app)

    from .routes import bp as routes_bp

    app.register_blueprint(routes_bp)

    return app
