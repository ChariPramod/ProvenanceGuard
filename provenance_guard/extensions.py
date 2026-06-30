"""Shared Flask extensions.

The ``Limiter`` is a module-level singleton so the ``@limiter.limit`` decorator
can be applied to the ``/submit`` view in ``routes.py``. It is bound to each app
in ``create_app`` via ``limiter.init_app``. No default limits are configured, so
only routes that opt in (currently just ``/submit``) are rate-limited.
"""

import config
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[],
    storage_uri=config.RATE_LIMIT_STORAGE_URI,
)
