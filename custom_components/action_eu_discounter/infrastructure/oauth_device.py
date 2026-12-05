"""Opt-in OAuth 2.0 device authorization for an explicitly registered public client.

No private app credentials are embedded. Endpoints are obtained from Action.com's
observed issuer discovery documents, not guessed. RFC 8628 polling is rate limited.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from time import monotonic, time
from urllib.parse import urlsplit
from uuid import uuid4

from aiohttp import ClientError

ISSUERS = (
    "https://fidm.eu1.gigya.com/oidc/op/v1.0/4_biN1HflUZMQEQFsg9m60VA",
    "https://fidm.eu1.gigya.com/oidc/op/v1.0/4_vMxFLLzfMu6uQMqu8Ntqgg",
)
DEVICE_GRANT = "urn:ietf:params:oauth:grant-type:device_code"


class OAuthError(Exception):
    """Sanitized error; never include token responses or credentials."""


def trusted_url(value, *, issuer_only=False):
    """Allow only HTTPS provider endpoints; reject credentials and unexpected ports."""
    if not isinstance(value, str):
        raise OAuthError("invalid_endpoint")
    try:
        url = urlsplit(value)
        host = url.hostname or ""
        allowed = (host == "fidm.eu1.gigya.com" if issuer_only else
                   any(host == suffix or host.endswith("." + suffix)
                       for suffix in ("gigya.com", "action.com")))
        if (url.scheme != "https" or not allowed or url.username or url.password
                or url.port not in (None, 443) or url.fragment):
            raise OAuthError("invalid_endpoint")
    except ValueError:
        raise OAuthError("invalid_endpoint") from None
    return value


@dataclass
class DeviceChallenge:
    device_code: str = field(repr=False)
    user_code: str
    verification_uri: str
    expires: float
    interval: int
    next_poll: float


def parse_token(result, *, now=None, previous=None):
    """Require a bearer access token and a positive lifetime; preserve rotated refresh tokens."""
    previous = previous or {}
    if not isinstance(result, dict) or result.get("error"):
        raise OAuthError("token_rejected")
    access = result.get("access_token")
    expires = result.get("expires_in")
    if (not isinstance(access, str) or not access or any(c.isspace() for c in access)
            or str(result.get("token_type", "")).casefold() != "bearer"):
        raise OAuthError("invalid_token")
    try:
        expires = int(expires)
        if expires <= 0:
            raise ValueError
    except (TypeError, ValueError, OverflowError):
        raise OAuthError("invalid_token") from None
    refresh = result.get("refresh_token", previous.get("refresh_token"))
    if refresh is not None and (not isinstance(refresh, str) or not refresh):
        raise OAuthError("invalid_token")
    return {**previous, "access_token": access, "refresh_token": refresh,
            "expires_at": (time() if now is None else now) + expires}


class OAuthClient:
    """Shared token and userinfo transport for Action.com OAuth clients."""

    def __init__(self, session, client_id):
        self.session = session
        self.client_id = client_id

    def _validate_endpoint(self, url):
        trusted_url(url, issuer_only=True)

    async def _json(self, url, *, data=None, bearer=None, allow_error=False):
        self._validate_endpoint(url)
        headers = {"Accept": "application/json"}
        if bearer:
            headers["Authorization"] = "Bearer " + bearer
        try:
            request = (self.session.get(url, headers=headers, timeout=15, allow_redirects=False)
                       if data is None else self.session.post(
                           url, data=data, headers=headers, timeout=15, allow_redirects=False))
            async with request as response:
                if 300 <= response.status < 400:
                    raise OAuthError("unexpected_redirect")
                if response.status == 429:
                    raise OAuthError("rate_limited")
                result = await response.json()
                if not isinstance(result, dict):
                    raise OAuthError("invalid_response")
                if response.status >= 400 and not (allow_error and result.get("error")):
                    raise OAuthError("request_rejected")
                return result
        except (ClientError, TimeoutError, ValueError):
            raise OAuthError("request_failed") from None

    async def verify_user(self, access_token):
        """Require a successful OIDC userinfo response."""
        await self.account_subject(access_token)

    async def account_subject(self, access_token):
        """Return the stable subject from the provider's authenticated userinfo."""
        meta = await self.discover()
        data = await self._json(meta["userinfo_endpoint"], bearer=access_token)
        subject = data.get("sub")
        if not isinstance(subject, str) or not subject:
            raise OAuthError("userinfo_rejected")
        return subject

    async def refresh(self, token):
        if not token.get("refresh_token"):
            raise OAuthError("reauth_required")
        result = await self.request_token({
            "grant_type": "refresh_token", "refresh_token": token["refresh_token"],
        })
        updated = parse_token(result, previous=token)
        await self.verify_user(updated["access_token"])
        return updated

    async def request_token(self, data):
        """Exchange a grant without following redirects."""
        meta = await self.discover()
        return await self._json(
            meta["token_endpoint"], data={**data, "client_id": self.client_id}
        )


class OAuthDeviceClient(OAuthClient):
    """Device grant client for an Action.com-authorized client ID, supplied by the user."""

    def __init__(self, session, issuer, client_id):
        if issuer not in ISSUERS or not isinstance(client_id, str) or not client_id.strip():
            raise OAuthError("invalid_client")
        super().__init__(session, client_id.strip())
        self.issuer = issuer
        self.metadata = None

    async def discover(self):
        if self.metadata is None:
            data = await self._json(self.issuer + "/.well-known/openid-configuration")
            if data.get("issuer", "").rstrip("/") != self.issuer:
                raise OAuthError("invalid_issuer")
            for key in ("device_authorization_endpoint", "token_endpoint", "userinfo_endpoint"):
                trusted_url(data.get(key), issuer_only=True)
            self.metadata = data
        return self.metadata

    async def start(self, scope):
        meta = await self.discover()
        result = await self._json(meta["device_authorization_endpoint"], data={
            "client_id": self.client_id, "scope": scope or "openid",
        })
        try:
            uri = trusted_url(result.get("verification_uri_complete") or result["verification_uri"])
            code = result["device_code"]
            user_code = result["user_code"]
            lifetime = int(result["expires_in"])
            interval = max(5, int(result.get("interval", 5)))
            if not all(isinstance(x, str) and x for x in (code, user_code)) or lifetime <= 0:
                raise ValueError
        except (KeyError, TypeError, ValueError, OverflowError):
            raise OAuthError("invalid_challenge") from None
        now = monotonic()
        return DeviceChallenge(code, user_code, uri, now + lifetime, interval, now + interval)

    async def poll(self, challenge):
        now = monotonic()
        if now >= challenge.expires:
            raise OAuthError("expired_token")
        if now < challenge.next_poll:
            raise OAuthError("authorization_pending")
        meta = await self.discover()
        try:
            result = await self._json(meta["token_endpoint"], data={
                "grant_type": DEVICE_GRANT, "client_id": self.client_id,
                "device_code": challenge.device_code,
            }, allow_error=True)
        except OAuthError as err:
            if str(err) in ("request_failed", "rate_limited"):
                challenge.interval += 5
            raise
        finally:
            challenge.next_poll = monotonic() + challenge.interval
        error = result.get("error")
        if error == "slow_down":
            challenge.interval += 5
            challenge.next_poll = monotonic() + challenge.interval
            raise OAuthError("authorization_pending")
        if error in ("authorization_pending", "expired_token", "access_denied"):
            raise OAuthError(error)
        token = parse_token(result, previous={"issuer": self.issuer, "client_id": self.client_id,
                                              "grant_id": uuid4().hex})
        await self.verify_user(token["access_token"])
        return token
