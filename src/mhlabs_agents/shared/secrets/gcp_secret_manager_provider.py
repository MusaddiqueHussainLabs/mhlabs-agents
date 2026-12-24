import asyncio

import structlog
from google.cloud import secretmanager

from mhlabs_agents.shared.constants import (
    SECRETS_PROVIDER_GCP_SECRET_MANAGER,
)
from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider

logger = structlog.get_logger(__name__)


class GcpSecretManagerProvider(BaseSecretsProvider):
    provider_name = SECRETS_PROVIDER_GCP_SECRET_MANAGER

    """
    Google Cloud Secret Manager secrets provider.

    Uses Application Default Credentials via the default
    SecretManagerServiceClient() constructor — the local credential file left
    by `gcloud auth application-default login` locally, Workload Identity
    (GKE) or an attached service account (Cloud Run/GCE) when deployed —
    identically in every environment.
    """

    def __init__(self, project_id: str) -> None:
        super().__init__()
        self._project_id = project_id
        self._client = secretmanager.SecretManagerServiceClient()

    def _secret_version_name(self, canonical_name: str) -> str:
        secret_id = canonical_name.lower()
        return f"projects/{self._project_id}/secrets/{secret_id}/versions/latest"

    async def _fetch(self, name: str) -> str | None:
        from google.api_core.exceptions import NotFound

        try:
            response = await asyncio.to_thread(
                self._client.access_secret_version, name=self._secret_version_name(name)
            )
        except NotFound:
            return None
        return response.payload.data.decode("UTF-8")
