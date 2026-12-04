import asyncio
import json
import aiohttp
from .supervisor import APIError, segment


MARKETPLACE_BRIDGE_ID = "smart_house_update_manager_marketplace_update"
MARKETPLACE_BRIDGE_ALIAS = "SHUM - Atualização do Marketplace"

# Home Assistant intentionally evaluates Marketplace consent differently for a
# direct user call and for an automation/script call.  The latter runs without
# a user and is allowed once any real user has accepted the first-run warning.
# Keep this helper owned by SHUM instead of asking the operator to update each
# Marketplace entity manually.
MARKETPLACE_BRIDGE_CONFIG = {
    "alias": MARKETPLACE_BRIDGE_ALIAS,
    "mode": "queued",
    "max": 10,
    "fields": {
        "update_entity_id": {
            "name": "Entidade de atualização",
            "description": "Entidade update.* que o SHUM deve instalar.",
            "required": True,
            "selector": {"entity": {"domain": ["update"]}},
        },
        "version": {
            "name": "Versão",
            "description": "Versão alvo opcional; vazio usa a versão mais recente.",
            "required": False,
            "selector": {"text": {}},
        },
    },
    "sequence": [
        {
            "choose": [
                {
                    "conditions": [
                        {
                            "condition": "template",
                            "value_template": "{{ version is defined and version | length > 0 }}",
                        }
                    ],
                    "sequence": [
                        {
                            "action": "update.install",
                            "target": {"entity_id": "{{ update_entity_id }}"},
                            "data": {"version": "{{ version }}"},
                        }
                    ],
                }
            ],
            "default": [
                {
                    "action": "update.install",
                    "target": {"entity_id": "{{ update_entity_id }}"},
                }
            ],
        }
    ],
}


class HomeAssistant:
    def __init__(self, session, supervisor_token, base="http://supervisor/core", admin_token=""):
        self.session, self.supervisor_token, self.base = session, supervisor_token, base
        self.admin_token = (admin_token or "").strip()
        self.token = self.admin_token or self.supervisor_token

    def set_admin_token(self, admin_token):
        """Switch HA API calls without changing the Supervisor API client."""
        self.admin_token = (admin_token or "").strip()
        self.token = self.admin_token or self.supervisor_token

    async def request(self, method, path, body=None, timeout=30):
        try:
            async with self.session.request(method, self.base + "/api/" + path, json=body,
                    headers={"Authorization": f"Bearer {self.token}"},
                    timeout=aiohttp.ClientTimeout(total=timeout)) as response:
                raw = await response.text()
                if response.status >= 400:
                    detail = raw[:4000]
                    try:
                        detail = json.loads(raw)
                    except (TypeError, ValueError):
                        pass
                    raise APIError(response.status, method == "POST" and response.status >= 500, detail)
                # Home Assistant services commonly return 200/204 with an
                # empty body. The mutation is accepted; completion is still
                # proven later by validate_update().
                if not raw.strip() and method == "POST":
                    return {}
                return json.loads(raw)
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError):
            raise APIError(0, method == "POST") from None

    async def states(self):
        return await self.request("GET", "states")

    async def entity(self, entity_id):
        return await self.request("GET", "states/" + segment(entity_id))

    async def registry(self):
        try:
            async with asyncio.timeout(30):
                async with self.session.ws_connect(self.base + "/websocket") as ws:
                    if (await ws.receive_json()).get("type") != "auth_required":
                        raise APIError()
                    await ws.send_json({"type": "auth", "access_token": self.token})
                    if (await ws.receive_json()).get("type") != "auth_ok":
                        raise APIError(401)
                    await ws.send_json({"id": 1, "type": "config/entity_registry/list"})
                    result = await ws.receive_json()
                    if not result.get("success") or not isinstance(result.get("result"), list):
                        raise APIError()
                    return {entry["entity_id"]: entry for entry in result["result"]}
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError):
            raise APIError() from None

    async def websocket_command(self, command, timeout=30):
        """Run a read-only Home Assistant WebSocket command with the app token."""
        try:
            async with asyncio.timeout(timeout):
                async with self.session.ws_connect(self.base + "/websocket") as ws:
                    if (await ws.receive_json()).get("type") != "auth_required":
                        raise APIError()
                    await ws.send_json({"type": "auth", "access_token": self.token})
                    if (await ws.receive_json()).get("type") != "auth_ok":
                        raise APIError(401)
                    await ws.send_json({"id": 1, "type": command})
                    result = await ws.receive_json()
                    if result.get("type") != "result" or result.get("id") != 1:
                        raise APIError()
                    if not result.get("success"):
                        raise APIError(400, False, result.get("error"))
                    return result.get("result") or {}
        except (aiohttp.ClientError, asyncio.TimeoutError, ValueError, KeyError):
            raise APIError() from None

    async def marketplace_info(self):
        """Return Marketplace diagnostics for the identity used by this App."""
        info = await self.websocket_command("marketplace/info")
        user = await self.websocket_command("auth/current_user")
        return {
            "warning_accepted": info.get("warning_accepted"),
            "version": info.get("version"),
            # Mode label only; never expose the token itself.
            "identity_mode": "admin_token" if self.admin_token else "supervisor_token",
            # Never return the user id or token to the Ingress UI.
            "user_name": user.get("name"),
            "is_admin": user.get("is_admin"),
            "is_owner": user.get("is_owner"),
        }

    async def ensure_marketplace_bridge(self):
        """Create the one-time userless script used for Marketplace installs."""
        path = f"config/script/config/{MARKETPLACE_BRIDGE_ID}"
        try:
            existing = await self.request("GET", path)
        except APIError as exc:
            if exc.status != 404:
                raise
            existing = None

        if existing is not None:
            if existing.get("alias") != MARKETPLACE_BRIDGE_ALIAS:
                raise APIError(409)
            return

        await self.request("POST", path, MARKETPLACE_BRIDGE_CONFIG)

    async def install(self, update, timeout):
        entity = await self.entity(update["id"])
        attrs = entity.get("attributes", {})
        if entity.get("state") != "on" or attrs.get("latest_version") != update["target"]:
            raise APIError(409)
        payload = {"entity_id": update["id"]}
        if attrs.get("supported_features", 0) & 2:
            payload["version"] = update["target"]
        if update.get("category") == "HACS_SOFTWARE":
            # A script created with an admin token does not impersonate the
            # user that created it. With an admin token, call update.install
            # directly so Home Assistant evaluates the service call with that
            # token's user context and Marketplace consent.
            if self.admin_token:
                return await self.request("POST", "services/update/install", payload, timeout)
            # Without an admin token, retain the userless bridge as a fallback
            # for instances where a real user already accepted the warning.
            await self.ensure_marketplace_bridge()
            return await self.request(
                "POST",
                f"services/script/{MARKETPLACE_BRIDGE_ID}",
                {"update_entity_id": update["id"], "version": update["target"]},
                timeout,
            )
        return await self.request("POST", "services/update/install", payload, timeout)

    async def notify(self, ident, message):
        await self.request("POST", "services/persistent_notification/create", {
            "notification_id": "shum_" + ident, "title": "Smart House Update Manager", "message": message})


def is_hacs_marketplace_warning(error):
    """Identify HACS's one-time Marketplace warning gate without guessing."""
    detail = getattr(error, "detail", None)
    if isinstance(detail, (dict, list)):
        detail = json.dumps(detail, ensure_ascii=False)
    text = str(detail or "").lower()
    return "marketplace" in text and "warning" in text and (
        "read" in text or "accept" in text or "aceit" in text)
