"""Limits the size of requests, and logs each one without anything about its content."""

from __future__ import annotations

import json
import logging
import secrets
import time

log = logging.getLogger("contextual_matching.requests")


class _TooLargeError(Exception):
    pass


class RequestMiddleware:
    """Gives every request an ID, refuses bodies over ``max_bytes`` and logs the duration."""

    def __init__(self, app, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        request_id = secrets.token_hex(6)
        start = time.perf_counter()
        status, received = 500, 0
        started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get("body", b""))
            if received > self.max_bytes:
                raise _TooLargeError
            return message

        async def app_send(message):
            # The framework answers a failed read with its own error. That one is replaced.
            if started or received <= self.max_bytes:
                await logged_send(message)

        async def logged_send(message):
            nonlocal status, started
            if message["type"] == "http.response.start":
                status, started = message["status"], True
                message["headers"] = [
                    *message.get("headers", []),
                    (b"x-request-id", request_id.encode()),
                    (b"x-content-type-options", b"nosniff"),
                ]
            await send(message)

        async def refuse():
            body = {"detail": f"Send at most {self.max_bytes // 1024**2} MB at a time."}
            await logged_send(
                {
                    "type": "http.response.start",
                    "status": 413,
                    "headers": [(b"content-type", b"application/json"), (b"connection", b"close")],
                }
            )
            await logged_send({"type": "http.response.body", "body": json.dumps(body).encode()})

        try:
            length = dict(scope["headers"]).get(b"content-length", b"0")
            if length.isdigit() and int(length) > self.max_bytes:
                await refuse()
            else:
                await self.app(scope, limited_receive, app_send)
                if received > self.max_bytes and not started:
                    await refuse()
        except _TooLargeError:
            if not started:
                await refuse()
        finally:
            # The route and not the path: paths hold pool IDs, which open a pool.
            route = getattr(scope.get("route"), "path", "-")
            log.info(
                "request=%s method=%s route=%s status=%d ms=%.0f%s",
                request_id,
                scope["method"],
                route,
                status,
                (time.perf_counter() - start) * 1000,
                "".join(f" {step}={ms}" for step, ms in scope.get("timings", {}).items()),
            )
