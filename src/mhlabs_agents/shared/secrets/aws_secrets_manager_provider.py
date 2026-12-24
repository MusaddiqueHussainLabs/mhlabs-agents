import asyncio

import boto3
import structlog

from mhlabs_agents.shared.constants import (
    SECRETS_PROVIDER_AWS_SECRETS_MANAGER,
)
from mhlabs_agents.shared.secrets.base_secrets_provider import BaseSecretsProvider

logger = structlog.get_logger(__name__)


class AwsSecretsManagerProvider(BaseSecretsProvider):
    provider_name = SECRETS_PROVIDER_AWS_SECRETS_MANAGER

    """
    AWS Secrets Manager secrets provider.

    Uses boto3's default credential chain — the CLI/SSO session found via
    `aws configure sso` locally, an IAM role (ECS task role, IRSA, EC2
    instance profile, Lambda execution role) when deployed — via a plain
    boto3.client() call with no explicit credentials passed, identically in
    every environment.
    """

    def __init__(self, region: str, prefix: str = "") -> None:
        super().__init__()
        self._region = region
        self._prefix = prefix
        self._client = boto3.client("secretsmanager", region_name=region)

    def _native_secret_name(self, canonical_name: str) -> str:
        native = canonical_name.lower()
        return f"{self._prefix}/{native}" if self._prefix else native

    async def _fetch(self, name: str) -> str | None:
        from botocore.exceptions import ClientError

        try:
            response = await asyncio.to_thread(
                self._client.get_secret_value, SecretId=self._native_secret_name(name)
            )
        except ClientError as e:
            if e.response.get("Error", {}).get("Code") == "ResourceNotFoundException":
                return None
            raise
        return response.get("SecretString", "")
