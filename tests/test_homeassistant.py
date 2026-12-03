import pytest

from app.homeassistant import HomeAssistant


class EmptyResponse:
    status = 200

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def text(self):
        return ""


class EmptySession:
    def request(self, *_args, **_kwargs):
        return EmptyResponse()


class WebSocket:
    def __init__(self, messages):
        self.messages = iter(messages)
        self.sent = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def receive_json(self):
        return next(self.messages)

    async def send_json(self, message):
        self.sent.append(message)


class WebSocketSession:
    def __init__(self):
        self.sockets = [
            WebSocket([
                {"type": "auth_required"}, {"type": "auth_ok"},
                {"id": 1, "type": "result", "success": True,
                 "result": {"warning_accepted": False, "version": "2026.12.0"}},
            ]),
            WebSocket([
                {"type": "auth_required"}, {"type": "auth_ok"},
                {"id": 1, "type": "result", "success": True,
                 "result": {"name": "Supervisor", "is_admin": True, "is_owner": False}},
            ]),
        ]

    def ws_connect(self, *_args, **_kwargs):
        return self.sockets.pop(0)


@pytest.mark.asyncio
async def test_successful_empty_post_response_is_accepted():
    ha = HomeAssistant(EmptySession(), "token")
    assert await ha.request("POST", "services/update/install", {}) == {}


@pytest.mark.asyncio
async def test_marketplace_info_reports_the_app_identity_without_token():
    ha = HomeAssistant(WebSocketSession(), "token")
    assert await ha.marketplace_info() == {
        "warning_accepted": False,
        "version": "2026.12.0",
        "user_name": "Supervisor",
        "is_admin": True,
        "is_owner": False,
    }
