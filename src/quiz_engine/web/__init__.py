"""Web frontend package (v2 Phase 2): FastAPI + htmx, server-rendered.

The web tier renders HTML and handles forms only — scoring, timing, and
session logic stay in the ``quiz_engine`` library (parity rule,
design/web-frontend.md §2.4).
"""

from .app import create_app

__all__ = ["create_app"]