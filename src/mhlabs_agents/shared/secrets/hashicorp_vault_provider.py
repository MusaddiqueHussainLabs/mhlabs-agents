import asyncio
from pathlib import Path

import hvac
import structlog

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.constants import (
    ENV_PRODUCTION,
    SECRETS_PROVIDER_HASHICORP_VAULT,
)
from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider

logger = structlog.get_logger(__name__)

_LOCAL_VAULT_TOKEN_PATH = Path.home() / ".vault-token"
_K8S_SERVICE_ACCOUNT_TOKEN_PATH = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")


class HashicorpVaultProvider(BaseSecretsProvider):
    provider_name = SECRETS_PROVIDER_HASHICORP_VAULT

    """
    HashiCorp Vault secrets provider.

    The one deliberate exception to "credentials resolve identically in every
    environment" — the fully open-source, self-hostable option
    has no cloud-vendor SDK doing local-dev-vs-deployed credential resolution
    on its behalf, so this is the only provider whose code explicitly
    branches on ENVIRONMENT: Kubernetes (or AppRole) auth when deployed to
    production, a short-lived CLI token (`vault login`) for local dev.
    """

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self._settings = settings
        self._client = hvac.Client(url=settings.VAULT_ADDR)
        self._authenticated = False

    def _read_local_vault_token(self) -> str:
        if _LOCAL_VAULT_TOKEN_PATH.exists():
            return _LOCAL_VAULT_TOKEN_PATH.read_text().strip()
        return ""

    async def _authenticate(self) -> None:
        if self._authenticated:
            return
        if self._settings.ENVIRONMENT == ENV_PRODUCTION:
            if _K8S_SERVICE_ACCOUNT_TOKEN_PATH.exists():
                # Deployed, in Kubernetes: exchange the pod's own service account token
                # for a Vault token via hvac's Kubernetes auth helper.
                await asyncio.to_thread(
                    self._client.auth.kubernetes.login,
                    role=self._settings.VAULT_K8S_ROLE,
                    jwt=_K8S_SERVICE_ACCOUNT_TOKEN_PATH.read_text(),
                )
            else:
                # Deployed, NOT in Kubernetes: AppRole auth with a restricted policy instead —
                # role_id/secret_id come from VAULT_ROLE_ID/VAULT_SECRET_ID, never a bare token.
                await asyncio.to_thread(
                    self._client.auth.approle.login,
                    role_id=self._settings.VAULT_ROLE_ID,
                    secret_id=self._settings.VAULT_SECRET_ID,
                )
        else:
            # Local dev: a short-lived CLI token from `vault login`, read from VAULT_TOKEN
            # or ~/.vault-token — hvac picks this up with token-based auth, no AppRole needed.
            self._client.token = self._settings.VAULT_TOKEN or self._read_local_vault_token()
        self._authenticated = True

    def _secret_path(self, canonical_name: str) -> tuple[str, str]:
        """canonical_name e.g. 'MONGODB-URI' -> ('mongodb', 'uri') -> secret/data/mongodb#uri."""
        parts = canonical_name.lower().split("-")
        resource, field = parts[0], "-".join(parts[1:]) or "value"
        return resource, field

    async def load_all(self, required, optional=()) -> None:
        await self._authenticate()
        await super().load_all(required, optional)

    async def _fetch(self, name: str) -> str | None:
        resource, field = self._secret_path(name)
        try:
            response = await asyncio.to_thread(
                self._client.secrets.kv.v2.read_secret_version, path=resource
            )
        except hvac.exceptions.InvalidPath:
            return None
        return response["data"]["data"].get(field)
