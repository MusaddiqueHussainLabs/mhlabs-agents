"""
03 — Your own workflow: two custom agents chained with WorkflowSpec.

Shows: a sequential workflow (researcher -> writer) registered declaratively, run directly with
run_workflow(), and then reached through the supervisor with ask(..., workflow=...). Each node after
the first automatically receives the previous agent's result as context.

    python examples/03_custom_workflow.py
"""
import asyncio

from pydantic import BaseModel

from mhlabs_agents import AgentSpec, Settings, WorkflowSpec, create_runtime


class Findings(BaseModel):
    topic: str
    key_points: list[str] = []


researcher = AgentSpec(
    name="researcher",
    description="Collects key points about a topic.",
    system_prompt="List 3 key points about the topic the user gives you and return the Findings result.",
    result_model=Findings,
    update_existing=True,
)
writer = AgentSpec(
    name="writer",
    description="Turns research findings into a short paragraph.",
    system_prompt="Write one short paragraph from the findings you are given.",  # result defaults to AgentTextResult
    update_existing=True,
)
pipeline = WorkflowSpec(
    name="brief_pipeline",
    description="Research a topic, then write a short brief about it.",
    agents=["researcher", "writer"],  # execution order
    update_existing=True,
)


async def main() -> None:
    async with await create_runtime(
        Settings(), agents=[researcher, writer], workflows=[pipeline], include_examples=False
    ) as rt:
        direct = await rt.run_workflow("brief_pipeline", "Vector databases")
        print("direct    :", direct.node_statuses)
        for agent_name, result in direct.agent_results.items():
            print(f"  {agent_name}: {result}")

        routed = await rt.ask("Write me a brief about vector databases", workflow="brief_pipeline")
        print("supervisor:", routed.status)


if __name__ == "__main__":
    asyncio.run(main())
