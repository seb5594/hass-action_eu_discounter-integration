"""Unit tests for the authorized public-client device flow."""
import asyncio
from unittest.mock import AsyncMock

import pytest

from custom_components.action_eu_discounter.infrastructure.oauth_device import (
    ISSUERS, DeviceChallenge, OAuthDeviceClient, OAuthError, parse_token, trusted_url,
)


def test_token_rotation_and_expiry():
    token = parse_token({"access_token": "access", "token_type": "Bearer", "expires_in": 3600,
                         "refresh_token": "new"}, now=100, previous={"refresh_token": "old"})
    assert token["refresh_token"] == "new"
    assert token["expires_at"] == 3700
    assert parse_token({"access_token": "a", "token_type": "Bearer", "expires_in": 10},
                       previous=token)["refresh_token"] == "new"


@pytest.mark.parametrize("url", ["http://www.action.com", "https://action.com.evil.test/",
                                "https://fidm.eu1.gigya.com@evil.test/"])
def test_untrusted_urls_rejected(url):
    with pytest.raises(OAuthError):
        trusted_url(url)


def test_early_poll_never_contacts_provider():
    async def run():
        client = OAuthDeviceClient(None, ISSUERS[0], "authorized-test-client")
        client.discover = AsyncMock()
        challenge = DeviceChallenge("device", "user", "https://www.action.com",
                                    float("inf"), 5, float("inf"))
        with pytest.raises(OAuthError, match="authorization_pending"):
            await client.poll(challenge)
        client.discover.assert_not_awaited()
    asyncio.run(run())


def test_slow_down_increases_interval():
    async def run():
        client = OAuthDeviceClient(None, ISSUERS[0], "authorized-test-client")
        client.discover = AsyncMock(return_value={"token_endpoint": ISSUERS[0]+"/token"})
        client._json = AsyncMock(return_value={"error": "slow_down"})
        challenge = DeviceChallenge("device", "user", "https://www.action.com", float("inf"), 5, 0)
        with pytest.raises(OAuthError, match="authorization_pending"):
            await client.poll(challenge)
        assert challenge.interval == 10
    asyncio.run(run())
