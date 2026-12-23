"""Request ID correlation and structured request logging middleware."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from core.observability.logging import request_id_var

logger = logging.getLogger("bhoomisetu.api.request")


class RequestContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        incoming = request.headers.get("X-Request-ID", "").strip()
        req_id = incoming if incoming and len(incoming) <= 128 else str(uuid.uuid4())
        token = request_id_var.set(req_id)
        request.state.request_id = req_id
        start = time.perf_counter()
        try:
            response = await call_next(request)
        finally:
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            logger.info(
                f"{request.method} {request.url.path} duration_ms={duration_ms}"
            )
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = req_id
        return response
