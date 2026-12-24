"""
02 — Your own agent, declared with AgentSpec (no subclassing).

Shows: a plain @tool, a structured result model, the system prompt, and include_examples=False so
only your agent is built. `update_existing=True` makes this file the source of truth for the agent's
stored config (without it, an existing database config is left untouched).

    python examples/02_custom_agent.py
"""
import asyncio

from langchain_core.tools import tool
from pydantic import BaseModel

from mhlabs_agents import AgentSpec, Settings, create_runtime


@tool
def get_population(city: str) -> str:
    """Look up the population of a city (demo data)."""
    return {"paris": "2.1 million", "tokyo": "14 million", "cairo": "10 million"}.get(
        city.lower(), "unknown"
    )


class CityFacts(BaseModel):
    """The structured result this agent must return."""

    city: str
    population: str
    comment: str = ""


city_agent = AgentSpec(
    name="city_facts",
    description="Answers questions about cities using the get_population tool.",
    system_prompt=(
        "You are a geography assistant. Use the get_population tool to look the city up, "
        "then return the CityFacts result."
    ),
    result_model=CityFacts,
    tools=[get_population],
    update_existing=True,
)


async def main() -> None:
    async with await create_runtime(Settings(), agents=[city_agent], include_examples=False) as rt:
        out = await rt.run_agent("city_facts", "How many people live in Tokyo?")
        print("status:", out.status)
        print("result:", out.result)  # a CityFacts instance


if __name__ == "__main__":
    asyncio.run(main())
