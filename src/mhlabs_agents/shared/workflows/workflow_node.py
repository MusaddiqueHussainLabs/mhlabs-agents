"""
Node factory functions for workflow graph construction.

This module provides the make_*_node() factory pattern for building LangGraph nodes.
These functions return async callables that update workflow state with node execution results,
capturing all errors into node_statuses/node_errors — nodes never raise out of themselves.

In a real (non-example) domain, these factories would typically live in workflows/<name>/nodes.py,
following exactly this shape. Here they reside under shared/workflows/ because the pattern itself
is reusable shared infrastructure.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from langchain_core.messages import convert_to_openai_messages

from mhlabs_agents.shared.constants import (
    AGENT_EXAMPLE_RESEARCH,
    AGENT_EXAMPLE_WRITER,
    NODE_EXAMPLE_RESEARCH,
    NODE_EXAMPLE_WRITER,
    STATUS_SUCCESS,
    STATUS_ERROR,
    ERR_WORKFLOW_NODE_FAILED,
    WORKFLOW_EXAMPLE,
)
from mhlabs_agents.shared.models.pydantic_io import (
    AgentInput,
    WorkflowResult,
)
from mhlabs_agents.shared.workflows.base_workflow import WorkflowState

if TYPE_CHECKING:
    from mhlabs_agents.agents.example_research.agent import ExampleResearchAgent
    from mhlabs_agents.agents.example_writer.agent import ExampleWriterAgent


def make_example_research_node(agent: "ExampleResearchAgent"):
    """
    Factory for the research node.

    Returns an async function that invokes the research agent, updating
    node_statuses and node_errors on both success and failure paths.
    Never raises.
    """

    async def research_node(state: WorkflowState) -> dict[str, Any]:
        node_statuses = dict(state["node_statuses"])
        node_errors = dict(state["node_errors"])

        try:
            agent_input = AgentInput(
                messages=convert_to_openai_messages(state["messages"]),
                thread_id=state["thread_id"],
                trace_id=state["trace_id"],
                context={"request_id": state.get("request_id")},
            )
            output = await agent.invoke(agent_input)
            node_statuses[NODE_EXAMPLE_RESEARCH] = STATUS_SUCCESS
            return {
                "agent_outputs": {**state["agent_outputs"], AGENT_EXAMPLE_RESEARCH: output},
                "node_statuses": node_statuses,
                "node_errors": node_errors,
            }
        except Exception as e:
            node_statuses[NODE_EXAMPLE_RESEARCH] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_RESEARCH] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE,
                node=NODE_EXAMPLE_RESEARCH,
                error=str(e),
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}

    return research_node


def make_example_writer_node(agent: "ExampleWriterAgent"):
    """
    Factory for the writer node.

    Reads the research node's output from agent_outputs, verifies its node_statuses entry
    before trusting it, then uses AgentInput.from_prior_outputs() to hand off context.
    Returns state updates or failure record — never raises.
    """

    async def writer_node(state: WorkflowState) -> dict[str, Any]:
        node_statuses = dict(state["node_statuses"])
        node_errors = dict(state["node_errors"])
        research_output = state["agent_outputs"].get(AGENT_EXAMPLE_RESEARCH)

        if (
            research_output is None
            or node_statuses.get(NODE_EXAMPLE_RESEARCH) != STATUS_SUCCESS
        ):
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_WRITER] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE,
                node=NODE_EXAMPLE_WRITER,
                error="upstream research node did not succeed",
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}

        try:
            # Concrete use of AgentInput.from_prior_outputs() — the reusable handoff pattern.
            agent_input = AgentInput.from_prior_outputs(
                research_output,
                request_id=state.get("request_id"),
                thread_id=state["thread_id"],
                trace_id=state["trace_id"],
            )
            output = await agent.invoke(agent_input)
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_SUCCESS
            return {
                "agent_outputs": {**state["agent_outputs"], AGENT_EXAMPLE_WRITER: output},
                "node_statuses": node_statuses,
                "node_errors": node_errors,
            }
        except Exception as e:
            node_statuses[NODE_EXAMPLE_WRITER] = STATUS_ERROR
            node_errors[NODE_EXAMPLE_WRITER] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=WORKFLOW_EXAMPLE,
                node=NODE_EXAMPLE_WRITER,
                error=str(e),
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}

    return writer_node


def make_agent_node(
    agent: Any,
    agent_name: str,
    node_name: str,
    workflow_name: str,
    previous: tuple[str, str] | None = None,
):
    """
    Generic node factory: runs `agent` as `node_name` of `workflow_name`.

    previous=None  -> the first node: the agent receives the workflow request messages.
    previous=(prev_node_name, prev_agent_name) -> the agent receives
        AgentInput.from_prior_outputs(<previous agent output>), and fails fast (without running)
        when the previous node did not succeed — the same semantics as the example workflow.
    Never raises: failures are recorded in node_statuses / node_errors.
    """

    async def agent_node(state: WorkflowState) -> dict[str, Any]:
        node_statuses = dict(state["node_statuses"])
        node_errors = dict(state["node_errors"])

        def fail(reason: str) -> dict[str, Any]:
            node_statuses[node_name] = STATUS_ERROR
            node_errors[node_name] = ERR_WORKFLOW_NODE_FAILED.format(
                workflow=workflow_name, node=node_name, error=reason
            )
            return {"node_statuses": node_statuses, "node_errors": node_errors}

        try:
            if previous is None:
                agent_input = AgentInput(
                    messages=convert_to_openai_messages(state["messages"]),
                    thread_id=state["thread_id"],
                    trace_id=state["trace_id"],
                    context={"request_id": state.get("request_id")},
                )
            else:
                prev_node, prev_agent = previous
                prior_output = state["agent_outputs"].get(prev_agent)
                if prior_output is None or node_statuses.get(prev_node) != STATUS_SUCCESS:
                    return fail(f"upstream node '{prev_node}' did not succeed")
                agent_input = AgentInput.from_prior_outputs(
                    prior_output,
                    request_id=state.get("request_id"),
                    thread_id=state["thread_id"],
                    trace_id=state["trace_id"],
                )
            output = await agent.invoke(agent_input)
            node_statuses[node_name] = STATUS_SUCCESS
            return {
                "agent_outputs": {**state["agent_outputs"], agent_name: output},
                "node_statuses": node_statuses,
                "node_errors": node_errors,
            }
        except Exception as e:
            return fail(str(e))

    return agent_node


def make_aggregator_node():
    """
    Factory for the aggregator node.

    Builds the final WorkflowResult from agent_outputs, node_statuses, and node_errors.
    Never raises.
    """

    async def aggregator_node(state: WorkflowState) -> dict[str, Any]:
        result = WorkflowResult(
            workflow_name=state["workflow_name"],
            agent_results={
                name: (output.result if output else None)
                for name, output in state["agent_outputs"].items()
            },
            node_statuses=state["node_statuses"],
            node_errors=state["node_errors"],
        )
        return {"workflow_result": result}

    return aggregator_node
