from __future__ import annotations

from pydantic import BaseModel

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.constants import (
    AGENT_EXAMPLE_RESEARCH,
    AGENT_EXAMPLE_WRITER,
    AGENT_SUPERVISOR,
    ERR_SEED_MISSING_REQUIRED_FIELD,
    NODE_AGGREGATOR,
    NODE_EXAMPLE_RESEARCH,
    NODE_EXAMPLE_WRITER,
    SKILL_DOC_SOURCE_OBJECT_STORAGE,
    SKILL_DRAFT_SUMMARY,
    SKILL_WEB_SEARCH,
    WORKFLOW_EXAMPLE,
    WORKFLOW_MODE_SEQUENTIAL,
)
from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
from mhlabs_agents.shared.db.repositories.workflow_repository import WorkflowRepository
from mhlabs_agents.shared.models.agent_config_document import (
    AgentConfigDocument,
    LLMConfig,
    PromptConfig,
)
from mhlabs_agents.shared.models.skill_document import SkillDocument
from mhlabs_agents.shared.models.workflow_document import WorkflowDocument, WorkflowNodeConfig
from mhlabs_agents.agents.example_research.agent import DEFAULT_SYSTEM_PROMPT as RESEARCH_DEFAULT_PROMPT
from mhlabs_agents.agents.example_writer.agent import DEFAULT_SYSTEM_PROMPT as WRITER_DEFAULT_PROMPT
from mhlabs_agents.agents.supervisor.agent import (
    DEFAULT_SYSTEM_PROMPT as SUPERVISOR_DEFAULT_PROMPT,
    DEFAULT_ROUTING_INSTRUCTIONS as SUPERVISOR_DEFAULT_ROUTING_INSTRUCTIONS,
)


class SeedMissingRequiredFieldError(Exception):
    """Raised when a required field for seeding is missing or empty."""

    pass


class SeedReport(BaseModel):
    collection: str
    inserted: int = 0
    skipped_existing: int = 0
    errors: list[str] = []


class SeederService:
    def __init__(
        self,
        config_repository: ConfigRepository,
        skill_repository: SkillRepository,
        workflow_repository: WorkflowRepository,
        settings: Settings,
    ) -> None:
        self._config_repo = config_repository
        self._skill_repo = skill_repository
        self._workflow_repo = workflow_repository
        self._settings = settings

    async def seed_agent_configs(self, actor: str = "system", include_examples: bool = True) -> SeedReport:
        """
        Upserts AgentConfigDocument for example_research/example_writer/supervisor using the
        exact required-field table — agent_name, display_name, description
        are explicit, non-optional arguments.

        If any of the three is missing/falsy, raises SeedMissingRequiredFieldError immediately —
        do not fall back to a blank string. This is the load-bearing lesson's real-bug
        history.

        Each agent also gets prompt.base populated from seed DEFAULT prompt text, clearly marked
        so these can be replaced with real agent module constants later (US-037/US-038/US-040).

        Idempotent: an existing agent_name is left untouched, counted in skipped_existing.
        """
        report = SeedReport(collection="agent_configs")

        agents_to_seed = [
            {
                "agent_name": AGENT_EXAMPLE_RESEARCH,
                "display_name": "Example Research Agent",
                "description": "Gathers findings and sources for a research request via web_search (stub).",
                "graph_recursion_limit": 25,
                "llm_streaming": True,
                "llm_max_tokens": 4096,
                "invocation_timeout_seconds": 120,
                "prompt_base": RESEARCH_DEFAULT_PROMPT,
            },
            {
                "agent_name": AGENT_EXAMPLE_WRITER,
                "display_name": "Example Writer Agent",
                "description": "Drafts a written summary from prior research findings via draft_summary (stub).",
                "graph_recursion_limit": 25,
                "llm_streaming": True,
                "llm_max_tokens": 4096,
                "invocation_timeout_seconds": 120,
                "prompt_base": WRITER_DEFAULT_PROMPT,
            },
            {
                "agent_name": AGENT_SUPERVISOR,
                "display_name": "Supervisor Agent",
                "description": "Routes requests to one or more registered workflows, adaptively or on explicit instruction.",
                "graph_recursion_limit": 15,
                "llm_streaming": True,
                "llm_max_tokens": 2048,
                "invocation_timeout_seconds": 180,
                "prompt_base": SUPERVISOR_DEFAULT_PROMPT,
                "prompt_routing_instructions": SUPERVISOR_DEFAULT_ROUTING_INSTRUCTIONS,
            },
        ]

        if not include_examples:
            agents_to_seed = [a for a in agents_to_seed if a["agent_name"] == AGENT_SUPERVISOR]

        for agent_spec in agents_to_seed:
            if not agent_spec.get("agent_name"):
                raise SeedMissingRequiredFieldError(
                    ERR_SEED_MISSING_REQUIRED_FIELD.format(
                        collection="agent_configs", key="<unknown>", field="agent_name"
                    )
                )
            if not agent_spec.get("display_name"):
                raise SeedMissingRequiredFieldError(
                    ERR_SEED_MISSING_REQUIRED_FIELD.format(
                        collection="agent_configs",
                        key=agent_spec["agent_name"],
                        field="display_name",
                    )
                )
            if not agent_spec.get("description"):
                raise SeedMissingRequiredFieldError(
                    ERR_SEED_MISSING_REQUIRED_FIELD.format(
                        collection="agent_configs",
                        key=agent_spec["agent_name"],
                        field="description",
                    )
                )

            existing = await self._config_repo.get(agent_spec["agent_name"])
            if existing:
                report.skipped_existing += 1
                continue

            prompt_config = PromptConfig(
                base=agent_spec["prompt_base"],
                routing_instructions=agent_spec.get("prompt_routing_instructions", ""),
            )

            config = AgentConfigDocument(
                agent_name=agent_spec["agent_name"],
                display_name=agent_spec["display_name"],
                description=agent_spec["description"],
                graph_recursion_limit=agent_spec["graph_recursion_limit"],
                llm=LLMConfig(
                    streaming=agent_spec["llm_streaming"],
                    max_tokens=agent_spec["llm_max_tokens"],
                    **self._settings.llm_seed_values(),
                ),
                invocation_timeout_seconds=agent_spec["invocation_timeout_seconds"],
                prompt=prompt_config,
                is_active=True,
            )

            await self._config_repo.upsert(config)
            report.inserted += 1

        return report

    async def seed_skills(self, actor: str = "system") -> SeedReport:
        """
        Upserts web_search (agent_name=example_research) and draft_summary
        (agent_name=example_writer), both is_builtin=True, tool_code=None,.

        Idempotent: skills that already exist are left untouched and counted in skipped_existing.
        """
        report = SeedReport(collection="skills")

        skills_to_seed = [
            {
                "name": SKILL_WEB_SEARCH,
                "display_name": "Web Search",
                "agent_name": AGENT_EXAMPLE_RESEARCH,
                "tool_description": "Search the web for current information relevant to the research request.",
            },
            {
                "name": SKILL_DRAFT_SUMMARY,
                "display_name": "Draft Summary",
                "agent_name": AGENT_EXAMPLE_WRITER,
                "tool_description": "Draft a written summary from a set of research findings.",
            },
        ]

        for skill_spec in skills_to_seed:
            existing = await self._skill_repo.get_by_name(
                skill_spec["name"], skill_spec["agent_name"]
            )
            if existing:
                report.skipped_existing += 1
                continue

            skill = SkillDocument(
                name=skill_spec["name"],
                display_name=skill_spec["display_name"],
                agent_name=skill_spec["agent_name"],
                tool_description=skill_spec["tool_description"],
                tool_code=None,
                is_builtin=True,
                doc_source=SKILL_DOC_SOURCE_OBJECT_STORAGE,
                doc_container="skill-docs",
                doc_blob_path=f"{skill_spec['agent_name']}/{skill_spec['name']}/SKILL.md",
            )

            await self._skill_repo.create(skill, actor)
            report.inserted += 1

        return report

    async def seed_workflows(self, actor: str = "system") -> SeedReport:
        """
        Upserts example_workflow's exact field values:
        workflow_name=example_workflow, is_builtin=true, agent_names=["example_research", "example_writer"],
        node_order=["example_research_node", "example_writer_node", "aggregator_node"],
        default_mode=WORKFLOW_MODE_SEQUENTIAL, can_run_parallel=false.

        Idempotent: workflows that already exist are left untouched and counted in skipped_existing.
        """
        report = SeedReport(collection="workflows")

        workflows_to_seed = [
            {
                "workflow_name": WORKFLOW_EXAMPLE,
                "display_name": "Example Workflow",
                "description": "Multi-agent workflow: research -> writer -> aggregator",
                "agent_names": [AGENT_EXAMPLE_RESEARCH, AGENT_EXAMPLE_WRITER],
                "node_order": [NODE_EXAMPLE_RESEARCH, NODE_EXAMPLE_WRITER, NODE_AGGREGATOR],
            },
        ]

        for workflow_spec in workflows_to_seed:
            existing = await self._workflow_repo.get(workflow_spec["workflow_name"])
            if existing:
                report.skipped_existing += 1
                continue

            nodes = [
                WorkflowNodeConfig(
                    node_name=NODE_EXAMPLE_RESEARCH,
                    agent_name=AGENT_EXAMPLE_RESEARCH,
                ),
                WorkflowNodeConfig(
                    node_name=NODE_EXAMPLE_WRITER,
                    agent_name=AGENT_EXAMPLE_WRITER,
                ),
                WorkflowNodeConfig(
                    node_name=NODE_AGGREGATOR,
                    agent_name="",
                ),
            ]

            workflow = WorkflowDocument(
                workflow_name=workflow_spec["workflow_name"],
                display_name=workflow_spec["display_name"],
                description=workflow_spec["description"],
                is_builtin=True,
                agent_names=workflow_spec["agent_names"],
                nodes=nodes,
                node_order=workflow_spec["node_order"],
                default_mode=WORKFLOW_MODE_SEQUENTIAL,
                can_run_parallel=False,
            )

            await self._workflow_repo.upsert(workflow)
            report.inserted += 1

        return report

    async def seed_all(self, actor: str = "system", include_examples: bool = True) -> list[SeedReport]:
        """
        Runs seed_agent_configs(), seed_skills(), seed_workflows() in that order, returns the SeedReports.
        include_examples=False seeds only the supervisor config — no example agents,
        skills or workflow.
        """
        reports = [await self.seed_agent_configs(actor, include_examples)]
        if include_examples:
            reports.append(await self.seed_skills(actor))
            reports.append(await self.seed_workflows(actor))
        return reports
