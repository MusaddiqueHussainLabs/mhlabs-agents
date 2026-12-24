"""
06 — Runtime-editable behaviour: change an agent's prompt and add a skill without redeploying.

Shows: agent configuration lives in MongoDB. ConfigRepository.update_prompt_fragment() changes a
prompt fragment in place (an agent picks the new prompt up the next time it is built, e.g. on restart), and
SkillRepository manages DB-driven skills (create -> update -> versions -> disable) with an audit trail.

    python examples/06_skills_and_prompts.py
"""
import asyncio
import uuid

from mhlabs_agents import AgentSpec, Settings, create_runtime
from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
from mhlabs_agents.shared.db.repositories.config_repository import ConfigRepository
from mhlabs_agents.shared.db.repositories.skill_repository import SkillRepository
from mhlabs_agents.shared.models.skill_document import SkillDocument

assistant = AgentSpec(
    name="editable_assistant",
    description="An assistant whose prompt is edited at runtime.",
    system_prompt="Answer politely.",
    update_existing=True,
)


async def main() -> None:
    async with await create_runtime(Settings(), agents=[assistant], include_examples=False) as rt:
        # --- prompts: edit in the database, no code change, no restart
        configs = ConfigRepository()
        await configs.update_prompt_fragment("editable_assistant", "base", "Answer politely and briefly.")
        print("stored prompt:", (await configs.get("editable_assistant")).prompt.base)

        # --- skills: DB-driven skills with versioning and an audit log
        skills = SkillRepository(audit_repository=AuditRepository())
        skill = await skills.create(
            SkillDocument(
                name=f"demo_echo_{uuid.uuid4().hex[:6]}",  # unique, so the example can be re-run
                display_name="Demo echo",
                agent_name="editable_assistant",
                tool_description="Echoes its input (example skill).",
                tool_code='def run(x: str) -> str: return f"Echo: {x}"',
            ),
            actor="example",
        )
        await skills.update(str(skill.id), {"tool_code": 'def run(x: str) -> str: return f"Echo v2: {x}"'}, actor="example")
        print("skill versions:", len(await skills.list_versions(str(skill.id))))
        await skills.disable(str(skill.id), actor="example")
        print("skill disabled; agent still answers:", (await rt.run_agent("editable_assistant", "Hello")).status)


if __name__ == "__main__":
    asyncio.run(main())
