"""Vercel Python Serverless entrypoint exposing the FastAPI application."""

from __future__ import annotations

import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlencode

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.api.app import app as fastapi_app


class VercelPathASGIWrapper:
    """Restore original request path passed via Vercel rewrite (?__vpath=$1)."""

    def __init__(self, inner_app) -> None:
        self.inner_app = inner_app

    async def __call__(self, scope, receive, send) -> None:
        if scope.get("type") == "http":
            raw_qs = scope.get("query_string", b"")
            if b"__vpath=" in raw_qs:
                qs_str = raw_qs.decode("latin-1")
                pairs = parse_qsl(qs_str, keep_blank_values=True)
                vpath = None
                filtered = []
                for k, v in pairs:
                    if k == "__vpath" and vpath is None:
                        vpath = v
                    else:
                        filtered.append((k, v))

                new_scope = dict(scope)
                new_scope["query_string"] = urlencode(filtered).encode("latin-1")
                current_path = new_scope.get("path", "").rstrip("/")
                if vpath is not None and current_path in ("/api/index.py", "/api/index", ""):
                    restored = "/" + vpath.lstrip("/")
                    new_scope["path"] = restored
                    new_scope["raw_path"] = restored.encode("utf-8")
                scope = new_scope

        await self.inner_app(scope, receive, send)


app = VercelPathASGIWrapper(fastapi_app)

__all__ = ["app", "VercelPathASGIWrapper"]
