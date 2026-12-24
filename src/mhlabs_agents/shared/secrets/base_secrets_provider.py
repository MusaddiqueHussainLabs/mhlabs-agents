import asyncio
from abc import ABC, abstractmethod
from collections.abc import Iterable

import structlog

from mhlabs_agents.shared.constants import (
    ERR_SECRETS_CACHE,
    ERR_SECRETS_LOAD,
    ERR_SECRETS_REQUIRED_MISSING,
    LOG_SECRETS_LOAD,
    LOG_SECRETS_LOAD_FAILED,
    LOG_SECRETS_OPTIONAL_MISSING,
)

logger = structlog.get_logger(__name__)


class SecretsCacheError(Exception):
    """Raised when a secret is requested but was not loaded at startup."""

    pass


class SecretsLoadError(Exception):
    """Raised when loading a secret fails."""

    pass


class BaseSecretsProvider(ABC):
    """
    Abstract base class for secrets providers (secrets contract v2).

    load_all(required, optional) fetches every name concurrently via the provider's
    _fetch(), caches the results in memory, and enforces required/optional semantics.
    Afterwards get()/get_optional() are O(1) cache lookups.
    """

    provider_name: str = "unknown"

    def __init__(self) -> None:
        self._cache: dict[str, str] = {}

    @abstractmethod
    async def _fetch(self, name: str) -> str | None:
        """
        Fetch one secret. Return None ONLY if the secret does not exist.
        Raise for everything else (auth failure, network error, throttling).
        """

    async def load_all(self, required: Iterable[str], optional: Iterable[str] = ()) -> None:
        required_names = list(dict.fromkeys(required))
        optional_names = [n for n in dict.fromkeys(optional) if n not in required_names]
        names = required_names + optional_names
        if not names:
            return

        async def load_one(name: str) -> tuple[str, str | None]:
            try:
                value = await self._fetch(name)
            except SecretsLoadError:
                raise
            except Exception as e:
                logger.error(LOG_SECRETS_LOAD_FAILED, secret_name=name, provider=self.provider_name, error=str(e))
                raise SecretsLoadError(
                    ERR_SECRETS_LOAD.format(secret=name, provider=self.provider_name, error=str(e))
                ) from e
            return name, value

        results = await asyncio.gather(*(load_one(n) for n in names))

        missing_required: list[str] = []
        for name, value in results:
            if value is None:
                if name in required_names:
                    missing_required.append(name)
                else:
                    logger.info(LOG_SECRETS_OPTIONAL_MISSING, secret_name=name, provider=self.provider_name)
                continue
            self._cache[name] = value
            logger.info(LOG_SECRETS_LOAD, secret_name=name, provider=self.provider_name)

        if missing_required:
            raise SecretsLoadError(
                ERR_SECRETS_REQUIRED_MISSING.format(
                    provider=self.provider_name, names=", ".join(missing_required)
                )
            )

    def get(self, secret_name: str) -> str:
        if secret_name not in self._cache:
            raise SecretsCacheError(ERR_SECRETS_CACHE.format(secret=secret_name))
        return self._cache[secret_name]

    def get_optional(self, secret_name: str, default: str = "") -> str:
        return self._cache.get(secret_name, default)

    def loaded_names(self) -> list[str]:
        return sorted(self._cache)

    async def close(self) -> None:
        """Release SDK clients/credentials. Default: nothing to release."""
