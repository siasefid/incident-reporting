import json
from collections.abc import Awaitable, Callable
from typing import Any

ASGIMessage = dict[str, Any]
ASGIReceive = Callable[[], Awaitable[ASGIMessage]]
ASGISend = Callable[[ASGIMessage], Awaitable[None]]

MAX_REQUEST_BODY_BYTES = 32 * 1024
CSP = (
    b"default-src 'self'; base-uri 'self'; connect-src 'self'; form-action 'self'; "
    b"frame-ancestors 'none'; img-src 'self' data:; object-src 'none'; "
    b"script-src 'self'; style-src 'self'"
)
SECURITY_HEADERS = (
    (b"content-security-policy", CSP),
    (b"referrer-policy", b"no-referrer"),
    (b"x-content-type-options", b"nosniff"),
    (b"x-frame-options", b"DENY"),
)


class ReleaseSecurityMiddleware:
    """Apply response headers and cap buffered HTTP request bodies."""

    def __init__(self, app: Callable[..., Awaitable[None]]) -> None:
        self.app = app

    async def __call__(
        self,
        scope: dict[str, Any],
        receive: ASGIReceive,
        send: ASGISend,
    ) -> None:
        response_started = False

        async def secured_send(message: ASGIMessage) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
                existing = {name.lower() for name, _ in message.get("headers", [])}
                message = {
                    **message,
                    "headers": [
                        *message.get("headers", []),
                        *[
                            (name, value)
                            for name, value in SECURITY_HEADERS
                            if name not in existing
                        ],
                    ],
                }
            await send(message)

        if scope["type"] != "http":
            await self.app(scope, receive, secured_send)
            return

        content_length = self._content_length(scope.get("headers", []))
        if content_length is not None and content_length > MAX_REQUEST_BODY_BYTES:
            await self._send_too_large(secured_send)
            return

        buffered: list[ASGIMessage] = []
        body_size = 0
        while True:
            message = await receive()
            buffered.append(message)
            if message["type"] == "http.disconnect":
                break
            if message["type"] != "http.request":
                continue
            body_size += len(message.get("body", b""))
            if body_size > MAX_REQUEST_BODY_BYTES:
                await self._send_too_large(secured_send)
                return
            if not message.get("more_body", False):
                break

        next_message = 0

        async def replay_receive() -> ASGIMessage:
            nonlocal next_message
            if next_message < len(buffered):
                message = buffered[next_message]
                next_message += 1
                return message
            return await receive()

        try:
            await self.app(scope, replay_receive, secured_send)
        except Exception:
            if response_started:
                raise
            body = b'{"detail":"Internal server error."}'
            await secured_send(
                {
                    "type": "http.response.start",
                    "status": 500,
                    "headers": [
                        (b"content-type", b"application/json"),
                        (b"content-length", str(len(body)).encode("ascii")),
                    ],
                }
            )
            await send({"type": "http.response.body", "body": body})

    @staticmethod
    def _content_length(headers: list[tuple[bytes, bytes]]) -> int | None:
        values = [value for name, value in headers if name.lower() == b"content-length"]
        for value in values:
            try:
                parsed_values = [int(item.strip()) for item in value.split(b",")]
            except ValueError:
                continue
            if any(length > MAX_REQUEST_BODY_BYTES for length in parsed_values):
                return MAX_REQUEST_BODY_BYTES + 1
        return None

    @staticmethod
    async def _send_too_large(send: ASGISend) -> None:
        body = json.dumps({"detail": "Request body exceeds the 32 KiB limit."}).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode("ascii")),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
