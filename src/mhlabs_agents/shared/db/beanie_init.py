from contextlib import AsyncExitStack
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
    Initialize Beanie using PyMongo's AsyncMongoClient.
    Returns the client so the application can manage its lifecycle.
    """
    client = AsyncMongoClient(settings.MONGODB_URI)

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

        return client

    except BaseException:
        await client.close()
        raise


class CheckpointerInitError(Exception):
    """Raised when checkpointer initialization fails."""

    pass


async def init_checkpointer(
    settings: Settings,
    config: MemoryConfig,
    resource_stack: AsyncExitStack,
) -> BaseCheckpointSaver:
    """
    Initialize the configured LangGraph checkpointer.

    Context-managed checkpoint connections are retained by resource_stack
    and released when the owning AgentRuntime shuts down.
    """
    if (
        settings.CHECKPOINTER == MEMORY_BACKEND_IN_MEMORY
        or settings.ENVIRONMENT == ENV_DEVELOPMENT
    ):
        return InMemorySaver()

    elif settings.CHECKPOINTER == MEMORY_BACKEND_REDIS:
        try:
            from langgraph.checkpoint.redis import RedisSaver

            return resource_stack.enter_context(
                RedisSaver.from_conn_string(settings.REDIS_URL)
            )
        except Exception as e:
            raise CheckpointerInitError(
                ERR_CHECKPOINTER_INIT.format(error=str(e))
            ) from e

    elif settings.CHECKPOINTER == MEMORY_BACKEND_MONGODB:
        try:
            from langgraph.checkpoint.mongodb import MongoDBSaver

            return resource_stack.enter_context(
                MongoDBSaver.from_conn_string(
                    conn_string=settings.MONGODB_URI,
                    db_name=settings.MONGODB_DB_NAME,
                )
            )
        except Exception as e:
            raise CheckpointerInitError(
                ERR_CHECKPOINTER_INIT.format(error=str(e))
            ) from e

    else:
        raise CheckpointerInitError(
            ERR_CHECKPOINTER_INIT.format(
                error=f"Unknown checkpointer backend: {settings.CHECKPOINTER}"
            )
        )
