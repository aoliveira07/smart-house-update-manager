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


@pytest.mark.asyncio
async def test_successful_empty_post_response_is_accepted():
    ha = HomeAssistant(EmptySession(), "token")
    assert await ha.request("POST", "services/update/install", {}) == {}
