import asyncio
from collections.abc import Awaitable, Callable

import structlog
from pymongo import AsyncMongoClient
from beanie import init_beanie
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument
from mhlabs_agents.shared.models.agent_config_document import MemoryConfig
from mhlabs_agents.shared.models.skill_document import SkillDocument
from mhlabs_agents.shared.models.skill_version_document import SkillVersionDocument
from mhlabs_agents.shared.models.workflow_document import WorkflowDocument
from mhlabs_agents.shared.models.audit_log_document import AuditLogDocument
from mhlabs_agents.shared.models.trace_document import TraceDocument
from mhlabs_agents.shared.constants import (
    MEMORY_BACKEND_IN_MEMORY,
    MEMORY_BACKEND_REDIS,
    MEMORY_BACKEND_MONGODB,
    ENV_DEVELOPMENT,
    ERR_CHECKPOINTER_INIT,
    ERR_MONGODB_UNREACHABLE,
    LOG_MONGODB_CONNECTED,
)

logger = structlog.get_logger(__name__)


async def init_beanie_db(settings: Settings) -> AsyncMongoClient:
    """
    pymongo.AsyncMongoClient (NOT motor.AsyncIOMotorClient).
    Database selected by ATTRIBUTE access: getattr(client, settings.MONGODB_DB_NAME).
    Bounded by MONGODB_CONNECT_TIMEOUT_MS and pinged, so an unreachable MongoDB fails fast with a
    clear StartupError. The caller owns (and must close) the returned client.
    """
    from mhlabs_agents.shared.config.startup import StartupError

    client = AsyncMongoClient(
        settings.MONGODB_URI,
        serverSelectionTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
        maxPoolSize=settings.MONGODB_MAX_POOL_SIZE,
        minPoolSize=settings.MONGODB_MIN_POOL_SIZE,
    )
    try:
        await client.admin.command("ping")
    except Exception as e:
        await client.close()
        try:
            from pymongo.uri_parser import parse_uri

            host = ",".join(f"{h}:{p}" for h, p in parse_uri(settings.MONGODB_URI)["nodelist"])
        except Exception:
            host = "<MONGODB-URI>"
        raise StartupError(
            ERR_MONGODB_UNREACHABLE.format(
                host=host, timeout_ms=settings.MONGODB_CONNECT_TIMEOUT_MS, error=type(e).__name__
            )
        ) from e
    try:
        database = getattr(client, settings.MONGODB_DB_NAME)
        await init_beanie(
            database=database,
            document_models=[
                SkillDocument,
                SkillVersionDocument,
                AgentConfigDocument,
                WorkflowDocument,
                AuditLogDocument,
                TraceDocument,
            ],
        )
    except BaseException:
        await client.close()
        raise
    logger.info(LOG_MONGODB_CONNECTED, db=settings.MONGODB_DB_NAME)
    return client


class CheckpointerInitError(Exception):
    """Raised when checkpointer initialization fails."""

    pass


async def _noop_close() -> None:
    return None


async def init_checkpointer(
    settings: Settings, config: MemoryConfig
) -> tuple[BaseCheckpointSaver, Callable[[], Awaitable[None]]]:
    """
 dispatch based on CHECKPOINTER setting. Returns (saver, closer); the caller (SystemRuntime)
    awaits closer() at shutdown.
    - in_memory (or ENVIRONMENT=development): InMemorySaver
    - redis: Redis-backed saver
    - mongodb: MongoDBSaver built from a bounded sync MongoClient (the package ships only a sync
      saver whose async methods wrap the blocking ones; from_conn_string() is a context manager and
      cannot be returned directly).
    """
    if settings.CHECKPOINTER == MEMORY_BACKEND_IN_MEMORY or settings.ENVIRONMENT == ENV_DEVELOPMENT:
        return InMemorySaver(), _noop_close
    return await build_backend_checkpointer(settings)


async def build_backend_checkpointer(
    settings: Settings,
) -> tuple[BaseCheckpointSaver, Callable[[], Awaitable[None]]]:
    """Build the CHECKPOINTER backend itself, without the development downgrade."""
    if settings.CHECKPOINTER == MEMORY_BACKEND_IN_MEMORY:
        return InMemorySaver(), _noop_close
    if settings.CHECKPOINTER == MEMORY_BACKEND_REDIS:
        try:
            from langgraph.checkpoint.redis import RedisSaver

            cm = RedisSaver.from_conn_string(settings.REDIS_URL)
            saver = cm.__enter__()

            async def close_redis() -> None:
                cm.__exit__(None, None, None)

            return saver, close_redis
        except Exception as e:
            raise CheckpointerInitError(ERR_CHECKPOINTER_INIT.format(error=str(e))) from e
    if settings.CHECKPOINTER == MEMORY_BACKEND_MONGODB:
        try:
            from langgraph.checkpoint.mongodb import MongoDBSaver
            from pymongo import MongoClient

            client = MongoClient(
                settings.MONGODB_URI,
                serverSelectionTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
                connectTimeoutMS=settings.MONGODB_CONNECT_TIMEOUT_MS,
            )
            saver = MongoDBSaver(
                client,
                db_name=settings.MONGODB_DB_NAME,
                checkpoint_collection_name=settings.LANGGRAPH_CHECKPOINTS_COLLECTION,
            )

            async def close_mongo() -> None:
                await asyncio.to_thread(client.close)

            return saver, close_mongo
        except Exception as e:
            raise CheckpointerInitError(ERR_CHECKPOINTER_INIT.format(error=str(e))) from e
    raise CheckpointerInitError(
        ERR_CHECKPOINTER_INIT.format(error=f"Unknown checkpointer backend: {settings.CHECKPOINTER}")
    )
