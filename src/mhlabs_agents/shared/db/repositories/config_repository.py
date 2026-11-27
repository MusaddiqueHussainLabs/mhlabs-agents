from mhlabs_agents.shared.models.agent_config_document import AgentConfigDocument


class ConfigRepository:
    async def get(self, agent_name: str) -> AgentConfigDocument | None:
        """Fetch an AgentConfigDocument by agent_name."""
        return await AgentConfigDocument.find_one(AgentConfigDocument.agent_name == agent_name)

    async def upsert(self, config: AgentConfigDocument) -> AgentConfigDocument:
        """
        Insert or return existing AgentConfigDocument.

        If a document with the same agent_name already exists, returns it without updating.
        If not, inserts and returns the new document.

        SeederService's idempotency (§25) relies on this behavior: it decides whether to skip
        or explicitly update based on the returned document, not on silent overwrites here.
        """
        existing = await self.get(config.agent_name)
        if existing:
            return existing

        await config.insert()
        return config

    async def update_prompt_fragment(self, agent_name: str, key: str, value: str) -> None:
        """
        Update a single prompt fragment field without replacing the whole document.

        Performs a targeted MongoDB $set on prompt.{key} to ensure concurrent updates
        to different fields don't clobber each other. Critical for SharedPromptStore's
        hot-reload (§19) scenarios.
        """
        await AgentConfigDocument.find(AgentConfigDocument.agent_name == agent_name).update(
            {"$set": {f"prompt.{key}": value}}
        )

    async def list_all(self) -> list[AgentConfigDocument]:
        """Fetch all AgentConfigDocuments."""
        return await AgentConfigDocument.find_all().to_list()
