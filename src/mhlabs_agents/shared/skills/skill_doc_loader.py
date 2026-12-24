from datetime import datetime, timedelta
from pathlib import Path

import httpx
import structlog
import yaml
from tenacity import (
    AsyncRetrying,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from mhlabs_agents.shared.constants import (
    ERR_SKILL_DOC_LOAD_FAILED,
    ERR_SKILL_DOC_VALIDATION,
    LOG_SKILL_DOC_CACHE_HIT,
    LOG_SKILL_DOC_CACHE_MISS,
    SKILL_DOC_SOURCE_LOCAL_PATH,
    SKILL_DOC_SOURCE_OBJECT_STORAGE,
    SKILL_DOC_SOURCE_URL,
)
from mhlabs_agents.shared.models.skill_document import SkillDocument
from mhlabs_agents.shared.storage.base_blob_storage_provider import (
    BaseBlobStorageProvider,
)

logger = structlog.get_logger(__name__)


class SkillDocLoadError(Exception):
    """Raised when skill documentation fails to load."""


class SkillDocValidationError(Exception):
    """Raised when skill documentation frontmatter validation fails."""


class SkillDocLoader:
    """Fetches and caches full SKILL.md content across three doc_source backends."""

    def __init__(
        self,
        blob_storage_provider: BaseBlobStorageProvider | None = None,
        http_timeout_seconds: float = 10.0,
    ) -> None:
        self._blob_storage_provider = blob_storage_provider
        self._http_timeout_seconds = http_timeout_seconds
        self._cache: dict[str, tuple[str, datetime]] = {}

    async def load(self, doc: SkillDocument) -> str:
        """
        Load the full SKILL.md content for a skill, dispatching on doc.doc_source.

        - object_storage: Downloads from blob storage with 3x exponential backoff retry
          (transient errors only, not 404/not-found which fails immediately).
        - url: Fetches from HTTPS URL with 3x exponential backoff retry (network errors/5xx only).
        - local_path: Reads local file with no retry (missing file fails immediately).

        Caches successful loads for doc.doc_cache_ttl_seconds. Parses YAML frontmatter
        and validates name/agent_name match doc.name/doc.agent_name. Raises
        SkillDocValidationError on mismatch, SkillDocLoadError after retries exhausted.
        """
        skill_id = str(doc.id)

        # Check cache
        if skill_id in self._cache:
            content, cached_at = self._cache[skill_id]
            if datetime.utcnow() < cached_at + timedelta(seconds=doc.doc_cache_ttl_seconds):
                logger.info(LOG_SKILL_DOC_CACHE_HIT, skill=doc.name)
                return content

        # Cache expired or not present
        logger.info(LOG_SKILL_DOC_CACHE_MISS, skill=doc.name)

        if doc.doc_source == SKILL_DOC_SOURCE_OBJECT_STORAGE:
            content = await self._load_from_object_storage(doc)
        elif doc.doc_source == SKILL_DOC_SOURCE_URL:
            content = await self._load_from_url(doc)
        elif doc.doc_source == SKILL_DOC_SOURCE_LOCAL_PATH:
            content = await self._load_from_local_path(doc)
        else:
            raise SkillDocLoadError(
                ERR_SKILL_DOC_LOAD_FAILED.format(
                    name=doc.name,
                    source=doc.doc_source,
                    error="Unknown doc_source",
                )
            )

        # Validate frontmatter
        self._validate_frontmatter(content, doc)

        # Cache the result
        self._cache[skill_id] = (content, datetime.utcnow())

        return content

    async def _load_from_object_storage(self, doc: SkillDocument) -> str:
        """Load from blob storage with 3x exponential backoff retry."""
        if not self._blob_storage_provider:
            raise SkillDocLoadError(
                ERR_SKILL_DOC_LOAD_FAILED.format(
                    name=doc.name,
                    source=SKILL_DOC_SOURCE_OBJECT_STORAGE,
                    error="blob_storage_provider not configured",
                )
            )

        try:
            async for attempt in AsyncRetrying(
                retry=retry_if_exception_type((OSError, TimeoutError)),
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=8),
            ):
                with attempt:
                    content_bytes = await self._blob_storage_provider.download(
                        doc.doc_container, doc.doc_blob_path
                    )
                    return content_bytes.decode("utf-8")
        except Exception as e:
            raise SkillDocLoadError(
                ERR_SKILL_DOC_LOAD_FAILED.format(
                    name=doc.name,
                    source=SKILL_DOC_SOURCE_OBJECT_STORAGE,
                    error=str(e),
                )
            ) from e

    async def _load_from_url(self, doc: SkillDocument) -> str:
        """Load from HTTPS URL with 3x exponential backoff retry on network/5xx errors."""
        try:
            async for attempt in AsyncRetrying(
                retry=retry_if_exception_type((httpx.RequestError, httpx.HTTPStatusError)),
                stop=stop_after_attempt(3),
                wait=wait_exponential(multiplier=1, min=1, max=8),
            ):
                with attempt:
                    async with httpx.AsyncClient(
                        timeout=self._http_timeout_seconds
                    ) as client:
                        response = await client.get(doc.doc_url)
                        response.raise_for_status()
                        return response.text
        except Exception as e:
            raise SkillDocLoadError(
                ERR_SKILL_DOC_LOAD_FAILED.format(
                    name=doc.name,
                    source=SKILL_DOC_SOURCE_URL,
                    error=str(e),
                )
            ) from e

    async def _load_from_local_path(self, doc: SkillDocument) -> str:
        """Load from local file system with no retry."""
        try:
            return Path(doc.local_doc_path).read_text(encoding="utf-8")
        except Exception as e:
            raise SkillDocLoadError(
                ERR_SKILL_DOC_LOAD_FAILED.format(
                    name=doc.name,
                    source=SKILL_DOC_SOURCE_LOCAL_PATH,
                    error=str(e),
                )
            ) from e

    def _validate_frontmatter(self, content: str, doc: SkillDocument) -> None:
        """Parse and validate YAML frontmatter matches SkillDocument fields."""
        lines = content.split("\n")
        if not lines or lines[0] != "---":
            raise SkillDocValidationError(
                ERR_SKILL_DOC_VALIDATION.format(
                    name=doc.name,
                    error="Missing frontmatter delimiter",
                )
            )

        end_idx = None
        for i in range(1, len(lines)):
            if lines[i] == "---":
                end_idx = i
                break

        if end_idx is None:
            raise SkillDocValidationError(
                ERR_SKILL_DOC_VALIDATION.format(
                    name=doc.name,
                    error="Unclosed frontmatter",
                )
            )

        frontmatter_str = "\n".join(lines[1:end_idx])
        try:
            frontmatter = yaml.safe_load(frontmatter_str) or {}
        except yaml.YAMLError as e:
            raise SkillDocValidationError(
                ERR_SKILL_DOC_VALIDATION.format(
                    name=doc.name,
                    error=f"Invalid YAML: {str(e)}",
                )
            ) from e

        # Validate name and agent_name
        if frontmatter.get("name") != doc.name:
            raise SkillDocValidationError(
                ERR_SKILL_DOC_VALIDATION.format(
                    name=doc.name,
                    error=f"Frontmatter name '{frontmatter.get('name')}' does not match SkillDocument.name '{doc.name}'",
                )
            )

        if frontmatter.get("agent_name") != doc.agent_name:
            raise SkillDocValidationError(
                ERR_SKILL_DOC_VALIDATION.format(
                    name=doc.name,
                    error=f"Frontmatter agent_name '{frontmatter.get('agent_name')}' does not match SkillDocument.agent_name '{doc.agent_name}'",
                )
            )

    def invalidate(self, skill_id: str) -> None:
        """Evict this skill's cached content immediately."""
        if skill_id in self._cache:
            del self._cache[skill_id]
