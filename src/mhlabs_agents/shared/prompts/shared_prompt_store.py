import structlog

from mhlabs_agents.shared.constants import (
    ERR_AGENT_CONFIG_NOT_FOUND,
    ERR_PROMPT_FRAGMENT_NOT_FOUND,
    LOG_SHARED_PROMPT_HOT_RELOAD,
    LOG_SHARED_PROMPT_LOAD,
    VALID_PROMPT_KEYS,
)
from mhlabs_agents.shared.db.repositories.config_repository import (
    ConfigRepository,
)
from mhlabs_agents.shared.models.agent_config_document import PromptConfig

logger = structlog.get_logger(__name__)


class AgentConfigNotFoundError(Exception):
    pass


class PromptFragmentNotFoundError(Exception):
    pass


class SharedPromptStore:
    def __init__(self, config_repository: ConfigRepository) -> None:
        self._config_repository = config_repository
        self._cache: dict[str, PromptConfig] = {}

    async def get_prompt_config(self, agent_name: str) -> PromptConfig:
        if agent_name in self._cache:
            return self._cache[agent_name]

        config = await self._config_repository.get(agent_name)
        if config is None:
            raise AgentConfigNotFoundError(
                ERR_AGENT_CONFIG_NOT_FOUND.format(agent_name=agent_name)
            )

        logger.info(
            LOG_SHARED_PROMPT_LOAD,
            agent_name=agent_name,
        )
        self._cache[agent_name] = config.prompt
        return config.prompt

    async def get_fragment(self, agent_name: str, key: str) -> str:
        if key not in VALID_PROMPT_KEYS:
            raise PromptFragmentNotFoundError(
                ERR_PROMPT_FRAGMENT_NOT_FOUND.format(key=key, agent=agent_name)
            )

        prompt_config = await self.get_prompt_config(agent_name)
        return getattr(prompt_config, key)

    async def build_system_prompt(self, agent_name: str) -> str:
        prompt_config = await self.get_prompt_config(agent_name)

        fragments = [
            prompt_config.base,
            prompt_config.constraints,
            prompt_config.tools_intro,
            prompt_config.context_preamble,
            prompt_config.output_contract,
        ]

        return "\n".join(fragment for fragment in fragments if fragment)

    async def update_fragment(
        self, agent_name: str, key: str, value: str, actor: str
    ) -> None:
        if key not in VALID_PROMPT_KEYS:
            raise PromptFragmentNotFoundError(
                ERR_PROMPT_FRAGMENT_NOT_FOUND.format(key=key, agent=agent_name)
            )

        await self._config_repository.update_prompt_fragment(agent_name, key, value)
        self.invalidate(agent_name)
        logger.info(
            LOG_SHARED_PROMPT_HOT_RELOAD,
            agent_name=agent_name,
            key=key,
            actor=actor,
        )

    def invalidate(self, agent_name: str) -> None:
        self._cache.pop(agent_name, None)

    def invalidate_all(self) -> None:
        self._cache.clear()
