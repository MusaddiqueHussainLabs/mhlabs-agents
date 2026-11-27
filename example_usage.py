"""
Simple usage example for mhlabs_agents.

Covers the four call paths from SPEC.md §2.2 that matter for your use case:
  1. Bootstrap the whole system once (agents + workflows + supervisor, all wired).
  2. Call one agent directly, no workflow involved.
  3. Call a specific workflow directly (agents run as LangGraph nodes inside it).
  4. Call the supervisor and let it pick the workflow at runtime based on the query
     (adaptive routing) -- plus the forced-routing variant when you already know
     which workflow you want.

Run with: python example_usage.py
"""

import asyncio

from mhlabs_agents.shared.config.settings import Settings
from mhlabs_agents.shared.config.startup import resolve_secrets
from mhlabs_agents.shared.models.pydantic_io import AgentInput, SupervisorInput
from mhlabs_agents.factory import create_full_system


async def main() -> None:
    settings = Settings()
    await resolve_secrets(settings)  # loads real secrets from the configured vault, mandatory (§8)

    # --- 1. Bootstrap everything once, at process start -----------------------
    # Wires every agent, every workflow, and the supervisor (SPEC.md §23 create_full_system()).
    # This is also what main.py and any long-running host (e.g. fastapi-boilerplate) call.
    supervisor, agents, workflows = await create_full_system(settings)

    # --- 2. Call ONE agent directly -- no workflow, no supervisor -------------
    research_agent = agents["example_research"]
    agent_result = await research_agent.invoke(
        AgentInput(messages=[{"role": "user", "content": "Summarize open-source LLM routing tools."}])
    )
    print("Single agent result:", agent_result.status, agent_result.result)

    # Streaming variant, same agent:
    # async for chunk in research_agent.astream(AgentInput(messages=[...])):
    #     ...

    # --- 3. Call a specific WORKFLOW directly ----------------------------------
    # Inside the workflow, agents run as LangGraph StateGraph nodes in sequence
    # (research_node -> writer_node -> aggregator_node, see SPEC.md §16).
    # Use this when the caller already knows which pipeline it wants every time.
    example_workflow = workflows["example_workflow"]
    workflow_result = await example_workflow.invoke(
        AgentInput(messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}])
    )
    print("Workflow result:", workflow_result.node_statuses, workflow_result.agent_results)

    # --- 4a. Supervisor, FORCED routing (you already know the workflow) -------
    forced_result = await supervisor.invoke(
        SupervisorInput(
            messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}],
            selected_workflow="example_workflow",  # bypasses the LLM entirely
        )
    )
    print("Forced routing result:", forced_result.status)

    # --- 4b. Supervisor, ADAPTIVE routing (dynamic -- depends on the query) ----
    # No selected_workflow / workflow_names given: the supervisor's own LLM looks
    # at the query, decides which registered workflow(s) apply, and calls the
    # matching run_workflow_* tool(s) itself. Add more workflows under workflows/
    # and register them (WorkflowRegistry) and the supervisor picks them up with
    # zero code changes on its side (SPEC.md §15 routing priority / §24 O in SOLID).
    adaptive_result = await supervisor.invoke(
        SupervisorInput(
            messages=[{"role": "user", "content": "Research and draft a summary on RAG evaluation."}],
        )
    )
    print("Adaptive routing result:", adaptive_result.status, adaptive_result.result)

    # --- 4c. Supervisor, ADAPTIVE routing, trivial non-workflow query ----------
    # Reproduction case: a simple query that doesn't need any workflow, to check
    # whether the run_workflow_* tool schema alone (bound but not necessarily
    # called) trips anything on the model call.
    trivial_result = await supervisor.invoke(
        SupervisorInput(messages=[{"role": "user", "content": "What is 2+2?"}])
    )
    print("MESSAGES:", trivial_result.messages)
    print("RESULT:", trivial_result.result)
    print("STATUS:", trivial_result.status, "ERROR:", trivial_result.error)


if __name__ == "__main__":
    asyncio.run(main())
