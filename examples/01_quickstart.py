"""
01 — Quick start: the built-in example agents, workflow and supervisor.

Shows: create_runtime() with defaults, then the three call paths through the runtime helpers
(run_agent, run_workflow, ask). Needs the local stack of README "Quick start" (MongoDB, vault with
the secrets seeded, a Groq key in the vault).

    python examples/01_quickstart.py
"""
import asyncio

from mhlabs_agents import Settings, create_runtime


async def main() -> None:
    # `async with` guarantees every connection is closed, even if something below raises.
    async with await create_runtime(Settings()) as rt:
        # 1) one agent, no workflow
        out = await rt.run_agent("example_research", "Summarize open-source LLM routing tools.")
        print("agent    :", out.status, out.result)

        # 2) one workflow (research -> writer -> aggregator)
        wf = await rt.run_workflow("example_workflow", "Research and draft a summary on RAG evaluation.")
        print("workflow :", wf.node_statuses)

        # 3) the supervisor routes the request for you (pass workflow="..." to force a route)
        sup = await rt.ask("What is 2+2?")
        print("supervisor:", sup.status, sup.result)


if __name__ == "__main__":
    asyncio.run(main())
