"""Unit tests for the direct POST login client (``infrastructure.direct_login``).

The client is a thin wrapper around a single HTTPS POST, so we exercise it entirely
through an ``aiohttp`` stub session. Each test maps one upstream shape (status + JSON
body) to an expected error code or :class:`DirectLoginResult`.
"""

from __future__ import annotations

import asyncio
import unittest

from custom_components.action_eu_discounter.infrastructure.direct_login import (
    ERR_INVALID_CREDENTIALS,
    ERR_PENDING_VERIFICATION,
    ERR_RATE_LIMITED,
    ERR_RECAPTCHA_REQUIRED,
    ERR_TRANSPORT,
    ERR_UNEXPECTED,
    DirectLoginClient,
    DirectLoginError,
    _accept_language_for,
    _cookie_header_from_jar,
    _localised_signin_path,
    _map_error,
)


class _Cookie:
    def __init__(self, key: str, value: str) -> None:
        self.key = key
        self.value = value


class _Response:
    def __init__(self, status: int, body: dict | None = None, cookies=None) -> None:
        self.status = status
        self._body = body or {}
        self.cookies = {c.key: c for c in (cookies or [])}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return False

    async def json(self, *_, **__):
        return self._body


class _Session:
    def __init__(self, responder) -> None:
        self._responder = responder
        self.calls: list[dict] = []

    def post(self, url: str, *, json=None, headers=None, timeout=None):
        self.calls.append({"url": url, "json": json, "headers": headers})
        return self._responder(url, json, headers)


class MapErrorTests(unittest.TestCase):
    def test_login_error_invalid_maps_to_invalid_credentials(self):
        self.assertEqual(_map_error(401, "LOGIN_ERROR_INVALID"), ERR_INVALID_CREDENTIALS)

    def test_pending_verification_specific_mapping(self):
        self.assertEqual(
            _map_error(401, "LOGIN_ERROR_PENDING_VERIFICATION"),
            ERR_PENDING_VERIFICATION,
        )

    def test_403_falls_back_to_recaptcha(self):
        self.assertEqual(_map_error(403, ""), ERR_RECAPTCHA_REQUIRED)

    def test_429_maps_to_rate_limited(self):
        self.assertEqual(_map_error(429, ""), ERR_RATE_LIMITED)

    def test_recaptcha_specific_code_mapping(self):
        self.assertEqual(
            _map_error(400, "LOGIN_ERROR_RECAPTCHA"),
            ERR_RECAPTCHA_REQUIRED,
        )

    def test_unknown_codes_fall_back_to_unexpected(self):
        self.assertEqual(_map_error(500, "WAT"), ERR_UNEXPECTED)


class HeaderHelperTests(unittest.TestCase):
    def test_accept_language_normalizes_country(self):
        self.assertEqual(_accept_language_for("de-de"), "de-DE,de;q=0.9,en;q=0.8")
        self.assertEqual(_accept_language_for("nl-be"), "nl-BE,nl;q=0.9,en;q=0.8")
        self.assertEqual(_accept_language_for("en"), "en,en;q=0.9,en;q=0.8")

    def test_cookie_header_rebuilds_from_cookies(self):
        cookies = [_Cookie("session", "abc"), _Cookie("csrf", "def")]
        self.assertEqual(
            _cookie_header_from_jar({c.key: c for c in cookies}),
            "session=abc; csrf=def",
        )

    def test_localized_signin_paths(self):
        self.assertEqual(_localised_signin_path("de-de"), "anmelden/")
        self.assertEqual(_localised_signin_path("nl-be"), "inloggen/")
        self.assertEqual(_localised_signin_path("pl-pl"), "zaloguj-sie/")
        self.assertEqual(_localised_signin_path("unknown"), "anmelden/")


class ClientRoundTripTests(unittest.TestCase):
    def _run(self, responder):
        session = _Session(responder)
        client = DirectLoginClient(session)  # type: ignore[arg-type]
        return session, client

    def test_success_returns_result_with_captured_cookies(self):
        def responder(url, body, headers):
            return _Response(200, cookies=[_Cookie("gigya_token", "x")])

        session, client = self._run(responder)
        result = asyncio.run(client.login("a@b.com", "pw", "de-de"))
        self.assertEqual(result.cookie_header, "gigya_token=x")
        self.assertEqual(result.account_label, "a@b.com")
        self.assertEqual(session.calls[0]["url"], "https://www.action.com/api/auth/login")
        self.assertEqual(
            session.calls[0]["headers"]["Referer"],
            "https://www.action.com/de-de/anmelden/",
        )

    def test_401_with_invalid_credentials(self):
        def responder(*_):
            return _Response(401, {"error": {"code": "LOGIN_ERROR_INVALID"}})

        _, client = self._run(responder)
        with self.assertRaises(DirectLoginError) as ctx:
            asyncio.run(client.login("a@b", "pw", "de-de"))
        self.assertEqual(ctx.exception.code, ERR_INVALID_CREDENTIALS)

    def test_403_with_no_code_becomes_recaptcha(self):
        def responder(*_):
            return _Response(403, {})

        _, client = self._run(responder)
        with self.assertRaises(DirectLoginError) as ctx:
            asyncio.run(client.login("a@b", "pw", "de-de"))
        self.assertEqual(ctx.exception.code, ERR_RECAPTCHA_REQUIRED)

    def test_429_rate_limit(self):
        def responder(*_):
            return _Response(429, {})

        _, client = self._run(responder)
        with self.assertRaises(DirectLoginError) as ctx:
            asyncio.run(client.login("a@b", "pw", "de-de"))
        self.assertEqual(ctx.exception.code, ERR_RATE_LIMITED)

    def test_transport_error_maps_to_transport(self):
        from aiohttp import ClientError

        def responder(*_):
            raise ClientError("boom")

        _, client = self._run(responder)
        with self.assertRaises(DirectLoginError) as ctx:
            asyncio.run(client.login("a@b", "pw", "de-de"))
        self.assertEqual(ctx.exception.code, ERR_TRANSPORT)

    def test_unexpected_on_200_without_cookies(self):
        def responder(*_):
            return _Response(200, cookies=[])

        _, client = self._run(responder)
        with self.assertRaises(DirectLoginError) as ctx:
            asyncio.run(client.login("a@b", "pw", "de-de"))
        self.assertEqual(ctx.exception.code, ERR_UNEXPECTED)


if __name__ == "__main__":
    unittest.main()
