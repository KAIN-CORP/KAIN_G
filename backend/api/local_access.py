"""Restrict the local control API to loopback hosts and trusted browser origins."""
from __future__ import annotations

import re

from starlette.responses import PlainTextResponse

DEV_ORIGINS = frozenset({
    "http://localhost:5173", "http://127.0.0.1:5173", "http://[::1]:5173",
})
_HOST = re.compile(r"(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]{1,5})?", re.I)


class LocalAccessMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] not in {"http", "websocket"}:
            return await self.app(scope, receive, send)
        headers = scope.get("headers", [])
        hosts = [v.decode("latin-1").lower() for k, v in headers if k.lower() == b"host"]
        origins = [v.decode("latin-1").lower() for k, v in headers if k.lower() == b"origin"]
        host = hosts[0] if len(hosts) == 1 else ""
        client = scope.get("client") or (None, None)
        # Starlette's in-process test transport has no network listener.
        valid_host = bool(_HOST.fullmatch(host)) or (host == "testserver" and client[0] == "testclient")
        scheme = {"ws": "http", "wss": "https"}.get(scope.get("scheme"), scope.get("scheme", "http"))
        valid_origin = not origins or (len(origins) == 1 and origins[0] in DEV_ORIGINS | {f"{scheme}://{host}"})
        if not valid_host or not valid_origin:
            if scope["type"] == "websocket":
                return await send({"type": "websocket.close", "code": 1008})
            return await PlainTextResponse("Local access only", status_code=403)(scope, receive, send)
        return await self.app(scope, receive, send)
