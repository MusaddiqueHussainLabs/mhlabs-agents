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
)


async def init_beanie_db(settings: Settings) -> AsyncMongoClient:
    """
    pymongo.AsyncMongoClient (NOT motor.AsyncIOMotorClient) per SPEC.md §6.
    Database selected by ATTRIBUTE access: getattr(client, settings.MONGODB_DB_NAME) —
    never client["db_name"].
    """
    client = AsyncMongoClient(settings.MONGODB_URI)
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
    return client


class CheckpointerInitError(Exception):
    """Raised when checkpointer initialization fails."""

    pass


async def init_checkpointer(
    settings: Settings, config: MemoryConfig
) -> BaseCheckpointSaver:
    """
    §17 three-way dispatch based on CHECKPOINTER setting:
    - in_memory: InMemorySaver (also used automatically if ENVIRONMENT=development)
    - redis: Redis-backed saver (requires langgraph-checkpoint-redis and REDIS_URL)
    - mongodb: MongoDB-backed saver (via langgraph-checkpoint-mongodb, requires MONGODB_URI)
    """
    if settings.CHECKPOINTER == MEMORY_BACKEND_IN_MEMORY or settings.ENVIRONMENT == ENV_DEVELOPMENT:
        return InMemorySaver()
    elif settings.CHECKPOINTER == MEMORY_BACKEND_REDIS:
        try:
            from langgraph.checkpoint.redis import RedisSaver

            return RedisSaver.from_conn_string(settings.REDIS_URL)
        except Exception as e:
            raise CheckpointerInitError(ERR_CHECKPOINTER_INIT.format(error=str(e))) from e
    elif settings.CHECKPOINTER == MEMORY_BACKEND_MONGODB:
        try:
            from langgraph.checkpoint.mongodb import MongoDBSaver

            return MongoDBSaver.from_conn_string(
                conn_string=settings.MONGODB_URI,
                db_name=settings.MONGODB_DB_NAME,
            )
        except Exception as e:
            raise CheckpointerInitError(ERR_CHECKPOINTER_INIT.format(error=str(e))) from e
    else:
        raise CheckpointerInitError(
            ERR_CHECKPOINTER_INIT.format(
                error=f"Unknown checkpointer backend: {settings.CHECKPOINTER}"
            )
        )
