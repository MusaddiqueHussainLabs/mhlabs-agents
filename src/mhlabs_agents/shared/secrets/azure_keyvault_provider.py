import asyncio

import structlog
from azure.core.exceptions import ResourceNotFoundError
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

from mhlabs_agents.shared.constants import (
    AZURE_KEYVAULT_CONNECTION_TIMEOUT_SECONDS,
    AZURE_KEYVAULT_RETRY_TOTAL,
    LOG_AZURE_EMULATOR_ACTIVE,
    SECRETS_PROVIDER_AZURE_KEYVAULT,
)
from mhlabs_agents.shared.secrets.azure_emulator import (
    build_emulator_secret_client,
    emulator_vault_url,
)
from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider

logger = structlog.get_logger(__name__)


class AzureKeyVaultProvider(BaseSecretsProvider):
    """
    Azure Key Vault secrets provider.

    Real vault: DefaultAzureCredential (managed identity when deployed, `az login` session locally).
    Emulator mode (floci-az, local development only): selected by passing emulator_endpoint.
    """

    provider_name = SECRETS_PROVIDER_AZURE_KEYVAULT

    def __init__(
        self,
        vault_url: str = "",
        emulator_endpoint: str = "",
        emulator_account: str = "",
    ) -> None:
        super().__init__()
        self._credential: DefaultAzureCredential | None = None
        if emulator_endpoint:
            self._vault_url = emulator_vault_url(emulator_endpoint, emulator_account)
            self._client: SecretClient = build_emulator_secret_client(emulator_endpoint, emulator_account)
            logger.info(LOG_AZURE_EMULATOR_ACTIVE, vault_url=self._vault_url)
        else:
            self._vault_url = vault_url
            self._credential = DefaultAzureCredential()
            self._client = SecretClient(
                vault_url=vault_url,
                credential=self._credential,
                retry_total=AZURE_KEYVAULT_RETRY_TOTAL,
                connection_timeout=AZURE_KEYVAULT_CONNECTION_TIMEOUT_SECONDS,
            )

    async def _fetch(self, name: str) -> str | None:
        try:
            secret = await asyncio.to_thread(self._client.get_secret, name)
        except ResourceNotFoundError:
            return None
        return secret.value

    async def close(self) -> None:
        await asyncio.to_thread(self._client.close)
        if self._credential is not None:
            await asyncio.to_thread(self._credential.close)
