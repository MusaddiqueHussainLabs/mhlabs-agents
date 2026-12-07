import structlog

from mhlabs_agents.shared.constants import (
    ERR_SECRETS_CONFIG_REQUIRED,
    SECRETS_PROVIDER_AZURE_KEYVAULT,
    SECRETS_PROVIDER_AWS_SECRETS_MANAGER,
    SECRETS_PROVIDER_GCP_SECRET_MANAGER,
    SECRETS_PROVIDER_HASHICORP_VAULT,
)
from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider
from mhlabs_agents.shared.secrets.azure_keyvault_provider import AzureKeyVaultProvider
from mhlabs_agents.shared.secrets.aws_secrets_manager_provider import AwsSecretsManagerProvider
from mhlabs_agents.shared.secrets.gcp_secret_manager_provider import GcpSecretManagerProvider
from mhlabs_agents.shared.secrets.hashicorp_vault_provider import HashicorpVaultProvider

logger = structlog.get_logger(__name__)


class StartupError(Exception):
    """Raised when startup validation fails."""

    pass


_SECRET_NAMES = [
    "MONGODB-URI",
    "ANTHROPIC-API-KEY",
    "AZURE-OPENAI-API-KEY",
    "AZURE-OPENAI-ENDPOINT",
    "AZURE-OPENAI-DEPLOYMENT-NAME",
    "LANGFUSE-PUBLIC-KEY",
    "LANGFUSE-SECRET-KEY",
    "AZURE-BLOB-CONNECTION-STRING",
]


def create_secrets_provider(settings: Settings) -> BaseSecretsProvider:
    """
    Factory dispatch for secrets provider selection (§4, §8) — the one place
    resolve_secrets() (below) and factory.py's create_managed_system() both
    construct the active BaseSecretsProvider from. SECRETS_PROVIDER is
    mandatory in every environment (§4) — each branch fails fast with
    StartupError if that provider's own required connection config is missing.
    """
    if settings.SECRETS_PROVIDER == SECRETS_PROVIDER_AZURE_KEYVAULT:
        if not settings.AZURE_KEY_VAULT_URL:
            raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
        return AzureKeyVaultProvider(settings.AZURE_KEY_VAULT_URL)
    elif settings.SECRETS_PROVIDER == SECRETS_PROVIDER_AWS_SECRETS_MANAGER:
        if not settings.AWS_SECRETS_MANAGER_REGION:
            raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
        return AwsSecretsManagerProvider(
            region=settings.AWS_SECRETS_MANAGER_REGION,
            prefix=settings.AWS_SECRETS_MANAGER_PREFIX,
        )
    elif settings.SECRETS_PROVIDER == SECRETS_PROVIDER_GCP_SECRET_MANAGER:
        if not settings.GCP_SECRET_MANAGER_PROJECT_ID:
            raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
        return GcpSecretManagerProvider(project_id=settings.GCP_SECRET_MANAGER_PROJECT_ID)
    elif settings.SECRETS_PROVIDER == SECRETS_PROVIDER_HASHICORP_VAULT:
        if not settings.VAULT_ADDR:
            raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
        return HashicorpVaultProvider(settings)
    else:
        raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)


async def resolve_secrets(
    settings: Settings, provider: BaseSecretsProvider | None = None
) -> None:
    """
    Called unconditionally at the top of every factory function (SPEC.md §23), in every
    environment including local development. No ENVIRONMENT-based bypass exists — this is a
    hard, permanent design decision (§8, §28), not something to make configurable. Dispatches
    to whichever SECRETS_PROVIDER is configured via create_secrets_provider() above.
    """
    provider = provider or create_secrets_provider(settings)

    try:
        await provider.load_all(_SECRET_NAMES)
        settings.apply_secrets(provider)
    finally:
        await provider.close()
