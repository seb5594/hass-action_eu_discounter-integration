"""Home Assistant application credentials for the Action.com browser login."""

from homeassistant.components.application_credentials import ClientCredential
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.config_entry_oauth2_flow import LocalOAuth2ImplementationWithPkce

from .infrastructure.oauth_authorization import AUTHORIZE_URL, TOKEN_URL, OAuthAuthorizationClient


class ActionOAuthImplementation(LocalOAuth2ImplementationWithPkce):
    """Generate an authorization URL with Home Assistant's signed state and PKCE."""

    def __init__(self, hass, auth_domain: str, credential: ClientCredential):
        super().__init__(hass, auth_domain, credential.client_id, AUTHORIZE_URL, TOKEN_URL)
        self._name = credential.name or "Action.com"
        self.client = OAuthAuthorizationClient(
            async_get_clientsession(hass), credential.client_id, credential.client_secret
        )

    @property
    def name(self) -> str:
        return self._name

    @property
    def extra_authorize_data(self) -> dict:
        return {**super().extra_authorize_data, "scope": "openid offline_access"}

    async def _token_request(self, data: dict) -> dict:
        return await self.client.request_token(data)


async def async_get_auth_implementation(hass, auth_domain: str, credential: ClientCredential):
    """Provide a fresh PKCE implementation for the credentials selected in Home Assistant."""
    return ActionOAuthImplementation(hass, auth_domain, credential)
