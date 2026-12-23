from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route
from starlette.testclient import TestClient

from backend.api.local_access import LocalAccessMiddleware


def test_local_control_rejects_untrusted_browser_requests():
    async def endpoint(request):
        return PlainTextResponse("ok")

    app = LocalAccessMiddleware(Starlette(routes=[Route("/", endpoint, methods=["GET", "POST"])]))
    with TestClient(app) as client:
        assert client.get("http://127.0.0.1/").status_code == 200
        assert client.post("http://127.0.0.1/", headers={"Origin": "http://localhost:5173"}).status_code == 200
        assert client.get("http://attacker.example/").status_code == 403
        assert client.post("http://127.0.0.1/", headers={"Origin": "https://attacker.example"}).status_code == 403
