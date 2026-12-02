"""Tests for Action's authorization-code and refresh token requests."""

import asyncio
from unittest.mock import AsyncMock, Mock

from custom_components.action_eu_discounter.infrastructure.oauth_authorization import (
    TOKEN_URL,
    USERINFO_URL,
    OAuthAuthorizationClient,
)


def test_code_exchange_and_refresh_use_the_production_endpoints():
    session = Mock()
    response = AsyncMock(status=200)
    response.__aenter__.return_value = response
    response.json.side_effect = [
        {"access_token": "first", "refresh_token": "refresh", "expires_in": 600},
        {
            "token_type": "Bearer", "access_token": "second",
            "refresh_token": "rotated", "expires_in": 600,
        },
        {"sub": "account"},
    ]
    session.post.return_value = session.get.return_value = response
    client = OAuthAuthorizationClient(session, "registered-client", "registered-secret")

    async def authorize():
        await client.request_token({
            "grant_type": "authorization_code",
            "code": "authorization-code",
            "redirect_uri": "https://my.home-assistant.io/redirect/oauth",
            "code_verifier": "pkce-verifier",
        })
        return await client.refresh({"refresh_token": "refresh", "grant_id": "original"})

    updated = asyncio.run(authorize())
    exchange, refresh = session.post.call_args_list
    assert exchange.args == refresh.args == (TOKEN_URL,)
    assert exchange.kwargs["data"] == {
        "grant_type": "authorization_code", "code": "authorization-code",
        "redirect_uri": "https://my.home-assistant.io/redirect/oauth",
        "code_verifier": "pkce-verifier",
        "client_id": "registered-client", "client_secret": "registered-secret",
    }
    assert refresh.kwargs["data"] == {
        "grant_type": "refresh_token", "refresh_token": "refresh",
        "client_id": "registered-client", "client_secret": "registered-secret",
    }
    assert not exchange.kwargs["allow_redirects"] and not refresh.kwargs["allow_redirects"]
    assert session.get.call_args.args == (USERINFO_URL,)
    assert session.get.call_args.kwargs["headers"]["Authorization"] == "Bearer second"
    assert updated["refresh_token"] == "rotated"
    assert updated["grant_id"] == "original"
