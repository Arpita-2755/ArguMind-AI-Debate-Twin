"""
Logging and request tracing, kept to what a free host's log viewer can
use: one key=value line per request on stdout, with an id that is also
returned to the client as X-Request-ID.
"""

import logging
import os
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request


LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()


def configure_logging() -> None:

    logging.basicConfig(
        level=LOG_LEVEL,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    # Uvicorn's own access log would duplicate ours.
    logging.getLogger("uvicorn.access").disabled = True


request_log = logging.getLogger("argumind.request")


def _route_template(request: Request) -> str:
    """/api/v1/debates/{debate_id}, not the id itself (no PII in logs)."""

    path = request.url.path
    template = getattr(request.scope.get("route"), "path", None)

    if not template:
        return path

    # Included routers report their own path without the prefix
    # (/debates/{debate_id}). Path parameters are single segments, so the
    # prefix is the URL's leading segments the template doesn't cover.
    path_parts = [p for p in path.split("/") if p]
    template_parts = [p for p in template.split("/") if p]
    prefix = path_parts[: max(0, len(path_parts) - len(template_parts))]

    return "/" + "/".join(prefix + template_parts)


class RequestLogMiddleware(BaseHTTPMiddleware):

    async def dispatch(self, request: Request, call_next):

        # Accept a caller's id (e.g. from a proxy) if it looks sane.
        incoming = request.headers.get("x-request-id", "")
        request_id = incoming if 0 < len(incoming) <= 64 and incoming.isprintable() else uuid.uuid4().hex[:16]

        started = time.perf_counter()

        try:
            response = await call_next(request)
        except Exception:
            request_log.exception(
                "request_id=%s method=%s route=%s status=500",
                request_id, request.method, _route_template(request),
            )
            raise

        duration_ms = (time.perf_counter() - started) * 1000

        # Liveness probes every few seconds would drown everything else.
        if request.url.path != "/health/live":
            request_log.info(
                "request_id=%s method=%s route=%s status=%s duration_ms=%.0f",
                request_id,
                request.method,
                _route_template(request),
                response.status_code,
                duration_ms,
            )

        response.headers["X-Request-ID"] = request_id

        return response
