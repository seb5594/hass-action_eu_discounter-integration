"""Action.com's production OAuth authorization-code endpoints and token transport."""

from .oauth_device import OAuthClient, OAuthError

# Action.com's production OpenID Connect discovery document advertises these endpoints.
OIDC_ENDPOINT = "https://gigya-api.login.action.com/oidc/op/v1.0/4_biN1HflUZMQEQFsg9m60VA"
AUTHORIZE_URL = f"{OIDC_ENDPOINT}/authorize"
TOKEN_URL = f"{OIDC_ENDPOINT}/token"
USERINFO_URL = f"{OIDC_ENDPOINT}/userinfo"


class OAuthAuthorizationClient(OAuthClient):
    """Exchange and refresh tokens for credentials registered by Action."""

    def __init__(self, session, client_id, client_secret):
        super().__init__(session, client_id)
        self._client_secret = client_secret

    def _validate_endpoint(self, url):
        if url not in (TOKEN_URL, USERINFO_URL):
            raise OAuthError("invalid_endpoint")

    async def discover(self):
        return {"token_endpoint": TOKEN_URL, "userinfo_endpoint": USERINFO_URL}

    async def request_token(self, data):
        return await super().request_token({**data, "client_secret": self._client_secret})
