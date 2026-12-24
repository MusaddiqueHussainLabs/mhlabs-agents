"""
floci-az (Azure emulator) client helpers — local development only.

The Azure Key Vault SDK insists on HTTPS and a bearer-challenge handshake, so emulator
mode supplies a static token credential, a transport that rewrites https:// to http://,
and verify_challenge_resource=False — the client recipe floci-az documents.
"""
import time

from azure.core.credentials import AccessToken, TokenCredential
from azure.core.pipeline.transport import RequestsTransport
from azure.keyvault.secrets import SecretClient

from mhlabs_agents.shared.constants import (
    AZURE_KEYVAULT_CONNECTION_TIMEOUT_SECONDS,
    AZURE_KEYVAULT_RETRY_TOTAL,
    FLOCI_AZ_FAKE_TOKEN,
    FLOCI_AZ_FAKE_TOKEN_TTL_SECONDS,
    FLOCI_AZ_KEYVAULT_SUFFIX,
)


class EmulatorCredential(TokenCredential):
    def get_token(self, *scopes, **kwargs) -> AccessToken:
        return AccessToken(FLOCI_AZ_FAKE_TOKEN, int(time.time()) + FLOCI_AZ_FAKE_TOKEN_TTL_SECONDS)


class ForceHttpTransport(RequestsTransport):
    def send(self, request, **kwargs):
        # Rewrite only for the duration of the send: newer azure-keyvault-secrets re-reads the request
        # URL after a 401 challenge, and a permanently rewritten http:// URL is refused by the SDK's
        # https enforcement ("Bearer token authentication is not permitted for non-TLS ... URLs").
        original = request.url
        request.url = original.replace("https://", "http://", 1)
        try:
            return super().send(request, **kwargs)
        finally:
            request.url = original


def emulator_vault_url(endpoint: str, account: str) -> str:
    """http://localhost:4577 -> https://localhost:4577/<account>-keyvault (SDK requires https)."""
    base = endpoint.rstrip("/")
    if base.startswith("http://"):
        base = "https://" + base[len("http://"):]
    return f"{base}/{account}{FLOCI_AZ_KEYVAULT_SUFFIX}"


def build_emulator_secret_client(endpoint: str, account: str) -> SecretClient:
    return SecretClient(
        vault_url=emulator_vault_url(endpoint, account),
        credential=EmulatorCredential(),
        transport=ForceHttpTransport(),
        verify_challenge_resource=False,
        retry_total=AZURE_KEYVAULT_RETRY_TOTAL,
        connection_timeout=AZURE_KEYVAULT_CONNECTION_TIMEOUT_SECONDS,
    )
