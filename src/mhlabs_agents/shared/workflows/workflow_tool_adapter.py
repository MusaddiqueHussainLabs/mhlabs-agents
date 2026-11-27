import json
from typing import Any, TYPE_CHECKING
from pydantic import BaseModel
from langchain_core.tools import BaseTool, tool

from mhlabs_agents.shared.constants import LABEL_WORKFLOW_TOOL_PREFIX
from mhlabs_agents.shared.models.pydantic_io import AgentInput

if TYPE_CHECKING:
    from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow


class WorkflowToolInput(BaseModel):
    """
    Input schema for workflow tools exposed via WorkflowToolAdapter.

    context_json (not an open dict[str, Any]) is deliberate: Azure OpenAI's strict/
    structured-output constrained decoding — engaged whenever a response_format is
    bound alongside this tool on the same create_agent() call, §10 — cannot express
    an unconstrained object in its grammar, and rejects the whole request with
    invalid_function_parameters once the model's generation reaches this tool's
    schema (SPEC.md §14). A plain nullable string is fully strict-mode-representable
    and is parsed internally via json.loads with a safe fallback to {}.
    """

    query: str
    request_id: str | None = None
    context_json: str | None = None
    thread_id: str | None = None


class WorkflowToolAdapter:
    """Wraps a BaseWorkflow and exposes it as a LangChain tool."""

    def __init__(self, workflow: "BaseWorkflow") -> None:
        self._workflow = workflow

    def as_tool(self) -> BaseTool:
        """
        Returns a LangChain tool that invokes the workflow.

        Tool name: f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow.workflow_name}"
        Args schema: WorkflowToolInput
        Description: workflow.description

        Invocation builds an AgentInput from the tool args, calls workflow.invoke(),
        and returns the output as JSON.
        """
        workflow = self._workflow
        tool_name = f"{LABEL_WORKFLOW_TOOL_PREFIX}{workflow.workflow_name}"

        @tool(args_schema=WorkflowToolInput)
        async def workflow_tool(
            query: str,
            request_id: str | None = None,
            context_json: str | None = None,
            thread_id: str | None = None,
        ) -> str:
            """Invoke a workflow and return its result as JSON."""
            context: dict[str, Any]
            try:
                context = json.loads(context_json) if context_json else {}
                if not isinstance(context, dict):
                    context = {}
            except (ValueError, TypeError):
                context = {}

            if request_id is not None:
                context["request_id"] = request_id

            agent_input_kwargs: dict[str, Any] = {
                "messages": [{"role": "user", "content": query}],
                "context": context,
            }
            if thread_id is not None:
                agent_input_kwargs["thread_id"] = thread_id
            agent_input = AgentInput(**agent_input_kwargs)

            output = await workflow.invoke(agent_input)
            return output.model_dump_json()

        workflow_tool.name = tool_name
        workflow_tool.description = workflow.description
        return workflow_tool
