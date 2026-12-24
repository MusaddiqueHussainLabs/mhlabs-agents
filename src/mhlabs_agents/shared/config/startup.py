import structlog

from mhlabs_agents.shared.constants import (
    ERR_SECRETS_CONFIG_REQUIRED,
    SECRETS_PROVIDER_AZURE_KEYVAULT,
    SECRETS_PROVIDER_AWS_SECRETS_MANAGER,
    SECRETS_PROVIDER_GCP_SECRET_MANAGER,
    SECRETS_PROVIDER_HASHICORP_VAULT,
    ENV_DEVELOPMENT,
    ERR_AZURE_EMULATOR_NOT_ALLOWED,
    LOG_SECRETS_ALREADY_RESOLVED,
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


def create_secrets_provider(settings: Settings) -> BaseSecretsProvider:
    """
    Factory dispatch for secrets provider selection — the one place
    resolve_secrets() (below) and factory.py's create_full_system() both
    construct the active BaseSecretsProvider from. SECRETS_PROVIDER is
    mandatory in every environment — each branch fails fast with
    StartupError if that provider's own required connection config is missing.
    """
    if settings.SECRETS_PROVIDER == SECRETS_PROVIDER_AZURE_KEYVAULT:
        if settings.AZURE_EMULATOR_ENDPOINT:
            if settings.ENVIRONMENT != ENV_DEVELOPMENT:
                raise StartupError(ERR_AZURE_EMULATOR_NOT_ALLOWED.format(environment=settings.ENVIRONMENT))
            return AzureKeyVaultProvider(
                emulator_endpoint=settings.AZURE_EMULATOR_ENDPOINT,
                emulator_account=settings.AZURE_EMULATOR_ACCOUNT,
            )
        if not settings.AZURE_KEY_VAULT_URL:
            raise StartupError(ERR_SECRETS_CONFIG_REQUIRED)
        return AzureKeyVaultProvider(vault_url=settings.AZURE_KEY_VAULT_URL)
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
) -> BaseSecretsProvider:
    """
    Resolve every secret from the configured provider into Settings — exactly once per Settings
    instance ("resolved exactly once"). Called unconditionally by create_runtime() in every
    environment, including local development; there is no ENVIRONMENT-based bypass.
    Returns the provider so callers reuse it instead of constructing another.
    """
    if settings._secrets_provider is not None:
        logger.info(LOG_SECRETS_ALREADY_RESOLVED, provider=settings.SECRETS_PROVIDER)
        return settings._secrets_provider
    provider = provider or create_secrets_provider(settings)
    required, optional = settings.secret_requirements()
    try:
        await provider.load_all(required, optional)
        settings.apply_secrets(provider)
    except BaseException:
        await provider.close()
        raise
    settings._secrets_provider = provider
    return provider
