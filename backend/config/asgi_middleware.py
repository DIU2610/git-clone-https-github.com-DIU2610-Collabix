import asyncio
import logging

logger = logging.getLogger("daphne.request")


class CancelErrorMiddleware:
    """Silence asyncio.CancelledError from client disconnects after response is sent.

    When a client disconnects (navigates away, refreshes, HTMX aborts) after
    receiving the HTTP response, Daphne cancels the asyncio task handling the
    request.  Python 3.14+ no longer silently swallows this, and the unhandled
    CancelledError propagates as a noisy traceback through the entire
    middleware stack.

    This middleware catches CancelledError *only when the response has already
    been sent* and logs it at DEBUG level.  If cancellation occurs before any
    response is written, the error is re-raised so the asyncio task lifecycle
    (cleanup, timeouts) is preserved correctly.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        response_sent = False

        async def wrapped_send(event):
            nonlocal response_sent
            if event["type"] == "http.response.start":
                response_sent = True
            await send(event)

        try:
            await self.app(scope, receive, wrapped_send)
        except asyncio.CancelledError:
            if response_sent:
                logger.debug(
                    "Request cancelled (client disconnected) — response already sent for %s %s",
                    scope.get("method", ""),
                    scope.get("path", ""),
                )
                return
            raise
