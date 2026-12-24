"""
Simple usage example for mhlabs_agents.

Covers the call paths:
  1. Bootstrap the whole system once (agents + workflows + supervisor, all wired).
  2. Call one agent directly, no workflow involved.
  3. Call a specific workflow directly.
  4. Call the supervisor: forced routing, adaptive routing, and a trivial non-workflow query.

Prerequisites (local dev): `docker compose up -d`, `python scripts/seed_local_secrets.py`,
`ollama run gpt-oss:20b`, and a `.env` copied from `.env.example`.

Run with: python example_usage.py
"""

import asyncio

from mhlabs_agents.factory import create_runtime
from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.models.pydantic_io import AgentInput, SupervisorInput


async def main() -> None:
    settings = Settings()

    # --- 1. Bootstrap everything once, at process start -----------------------
    # create_runtime() resolves secrets (mandatory, exactly once -- do NOT call resolve_secrets()
    # yourself), connects MongoDB, builds every agent/workflow/supervisor, and returns a runtime
    # that owns every open resource. Always release it (async with / finally) so connections close.
    async with await create_runtime(settings) as runtime:
        supervisor, agents, workflows = runtime.supervisor, runtime.agents, runtime.workflows

        # --- 2. Call ONE agent directly -- no workflow, no supervisor ---------
        agent_result = await agents["example_research"].invoke(
            AgentInput(messages=[{"role": "user", "content": "Summarize open-source LLM routing tools."}])
        )
        print("Single agent result:", agent_result.status, agent_result.result)

        # --- 3. Call a specific WORKFLOW directly -----------------------------
        workflow_result = await workflows["example_workflow"].invoke(
            AgentInput(messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}])
        )
        print("Workflow result:", workflow_result.node_statuses, workflow_result.agent_results)

        # --- 4a. Supervisor, FORCED routing ------------------------------------
        forced_result = await supervisor.invoke(
            SupervisorInput(
                messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}],
                selected_workflow="example_workflow",  # bypasses the LLM entirely
            )
        )
        print("Forced routing result:", forced_result.status)

        # --- 4b. Supervisor, ADAPTIVE routing ----------------------------------
        adaptive_result = await supervisor.invoke(
            SupervisorInput(
                messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}],
            )
        )
        print("Adaptive routing result:", adaptive_result.status, adaptive_result.result)

        # --- 4c. Supervisor, ADAPTIVE routing, trivial non-workflow query -------
        trivial_result = await supervisor.invoke(
            SupervisorInput(messages=[{"role": "user", "content": "What is 2+2?"}])
        )
        print("MESSAGES:", trivial_result.messages)
        print("RESULT:", trivial_result.result)
        print("STATUS:", trivial_result.status, "ERROR:", trivial_result.error)


if __name__ == "__main__":
    asyncio.run(main())
