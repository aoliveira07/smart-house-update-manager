import json
import pytest

from app.homeassistant import (
    MARKETPLACE_BRIDGE_ALIAS,
    MARKETPLACE_BRIDGE_ID,
    HomeAssistant,
)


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


class ConfigResponse:
    def __init__(self, status, raw):
        self.status = status
        self.raw = raw

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_args):
        return None

    async def text(self):
        return self.raw


class ConfigSession:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs.get("json")))
        if method == "GET":
            return ConfigResponse(404, "not found")
        return ConfigResponse(200, "")


class InstallSession:
    def __init__(self):
        self.calls = []

    def request(self, method, url, **kwargs):
        self.calls.append((method, url, kwargs))
        if method == "GET" and url.endswith("/api/states/update.test"):
            return ConfigResponse(200, json.dumps({
                "state": "on",
                "attributes": {"latest_version": "2", "supported_features": 2},
            }))
        return ConfigResponse(200, "")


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


def test_admin_token_is_preferred_and_can_fall_back_to_supervisor():
    ha = HomeAssistant(EmptySession(), "supervisor-token", admin_token="admin-token")
    assert ha.token == "admin-token"
    ha.set_admin_token("")
    assert ha.token == "supervisor-token"


@pytest.mark.asyncio
async def test_marketplace_info_reports_the_app_identity_without_token():
    ha = HomeAssistant(WebSocketSession(), "token")
    assert await ha.marketplace_info() == {
        "warning_accepted": False,
        "version": "2026.12.0",
        "identity_mode": "supervisor_token",
        "user_name": "Supervisor",
        "is_admin": True,
        "is_owner": False,
    }


@pytest.mark.asyncio
async def test_marketplace_bridge_is_created_once_for_userless_install():
    session = ConfigSession()
    ha = HomeAssistant(session, "token")
    await ha.ensure_marketplace_bridge()
    method, url, body = session.calls[1]
    assert method == "POST"
    assert url.endswith(f"/api/config/script/config/{MARKETPLACE_BRIDGE_ID}")
    assert body["alias"] == MARKETPLACE_BRIDGE_ALIAS
    assert body["sequence"]


@pytest.mark.asyncio
async def test_admin_token_hacs_install_uses_direct_service_without_bridge():
    session = InstallSession()
    ha = HomeAssistant(session, "supervisor-token", admin_token="admin-token")
    await ha.install({"id": "update.test", "target": "2", "category": "HACS_SOFTWARE"}, 60)
    assert session.calls[1][0] == "POST"
    assert session.calls[1][1].endswith("/api/services/update/install")
    assert session.calls[1][2]["headers"]["Authorization"] == "Bearer admin-token"
    assert session.calls[1][2]["json"] == {"entity_id": "update.test", "version": "2"}
    assert not any("config/script/config" in call[1] for call in session.calls)
