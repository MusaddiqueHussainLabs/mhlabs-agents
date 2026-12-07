import asyncio
from typing import Any
from datetime import datetime

import structlog
from langchain_core.tools import BaseTool

from mhlabs_agents.shared.agents.base_agent import BaseAgent
from mhlabs_agents.shared.constants import (
    AGENT_SUPERVISOR,
    ROUTING_STRATEGY_FORCED,
    ROUTING_STRATEGY_ORDERED,
    ROUTING_STRATEGY_ADAPTIVE,
    ROUTING_STRATEGY_ALL,
    WORKFLOW_MODE_SUPERVISOR_DECIDES,
    WORKFLOW_MODE_PARALLEL,
    ERR_SUPERVISOR_NO_WORKFLOWS,
    ERR_WORKFLOW_NOT_FOUND,
    LOG_SUPERVISOR_ROUTING_DECISION,
    STATUS_SUCCESS,
    STATUS_ERROR,
)
from mhlabs_agents.shared.models.pydantic_io import (
    SupervisorInput,
    SupervisorResult,
    AgentOutput,
    AgentInput,
    WorkflowExecutionRecord,
)
from mhlabs_agents.shared.workflows.workflow_registry import (
    WorkflowRegistry,
    WorkflowNotFoundError,
)

logger = structlog.get_logger(__name__)


class SupervisorNoWorkflowsError(Exception):
    """Raised when supervisor has no enabled workflows to route to."""

    pass


# DEFAULT — overridden by AgentConfigDocument.prompt once seeded (SeederService, §25)
DEFAULT_SYSTEM_PROMPT = (
    "You are a routing supervisor. You have access to workflows exposed as run_workflow_* "
    "tools. Given a request, decide which workflow(s) to run to satisfy it."
)

# routing_instructions default — governs ROUTING_STRATEGY_ADAPTIVE decisions specifically
DEFAULT_ROUTING_INSTRUCTIONS = (
    "When multiple workflows could apply, prefer the most specific one. If uncertain, call "
    "the single most relevant run_workflow_* tool rather than calling several speculatively."
)


class SupervisorAgent(BaseAgent):
    """
    Routes requests to registered workflows. Implements four routing strategies:
    - ROUTING_STRATEGY_FORCED: explicit selected_workflow
    - ROUTING_STRATEGY_ORDERED: run workflow_names in sequence or parallel
    - ROUTING_STRATEGY_ADAPTIVE: LLM decides via tool-calling
    - ROUTING_STRATEGY_ALL: run every enabled workflow

    Routing priority (evaluated top to bottom, first match wins):
    1. selected_workflow is not None → FORCED
    2. workflow_names non-empty → ORDERED
    3. workflow_mode == SUPERVISOR_DECIDES → ADAPTIVE (if workflows exist)
    4. Otherwise → ALL
    """

    def __init__(self, *args: Any, workflow_registry: WorkflowRegistry, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._workflow_registry = workflow_registry

    @property
    def agent_name(self) -> str:
        return AGENT_SUPERVISOR

    def _result_model(self):
        return SupervisorResult

    def _build_static_skills(self, mcp_tools: list[BaseTool]) -> list:
        return []

    def _build_native_tools(self) -> list[BaseTool]:
        return self._tool_registry.get_for_agent(AGENT_SUPERVISOR)

    async def invoke(
        self, input: "SupervisorInput", config: dict[str, Any] | None = None
    ) -> AgentOutput:
        """
        Route based on input parameters with four strategies.

        ROUTING_STRATEGY_FORCED: validate selected_workflow exists before any LLM call.
        ROUTING_STRATEGY_ORDERED: run workflow_names in sequence or parallel.
        ROUTING_STRATEGY_ADAPTIVE: enter compiled graph; LLM calls run_workflow_* tools.
        ROUTING_STRATEGY_ALL: every registered, enabled workflow.
        """
        if self._graph is None:
            from mhlabs_agents.shared.agents.base_agent import AgentNotBuiltError
            from mhlabs_agents.shared.constants import ERR_AGENT_NOT_BUILT

            raise AgentNotBuiltError(ERR_AGENT_NOT_BUILT.format(agent_name=self.agent_name))

        started_at = datetime.utcnow()

        # Routing priority (exact order from §15)
        if input.selected_workflow is not None:
            logger.info(
                LOG_SUPERVISOR_ROUTING_DECISION,
                routing_strategy=ROUTING_STRATEGY_FORCED,
                selected_workflow=input.selected_workflow,
            )
            # ROUTING_STRATEGY_FORCED: validate before any LLM call
            workflow_names = {wf.workflow_name for wf in self._workflow_registry.list_enabled()}
            if input.selected_workflow not in workflow_names:
                raise WorkflowNotFoundError(
                    ERR_WORKFLOW_NOT_FOUND.format(name=input.selected_workflow)
                )
            return await self._run_forced(input, started_at)

        if input.workflow_names:
            logger.info(
                LOG_SUPERVISOR_ROUTING_DECISION,
                routing_strategy=ROUTING_STRATEGY_ORDERED,
                workflow_names=input.workflow_names,
                mode=input.workflow_mode,
            )
            # ROUTING_STRATEGY_ORDERED
            if input.workflow_mode == WORKFLOW_MODE_PARALLEL:
                return await self._run_ordered_parallel(input, started_at)
            return await self._run_ordered_sequential(input, started_at)

        if input.workflow_mode == WORKFLOW_MODE_SUPERVISOR_DECIDES:
            enabled_workflows = self._workflow_registry.list_enabled()
            if not enabled_workflows:
                raise SupervisorNoWorkflowsError(ERR_SUPERVISOR_NO_WORKFLOWS)

            logger.info(
                LOG_SUPERVISOR_ROUTING_DECISION,
                routing_strategy=ROUTING_STRATEGY_ADAPTIVE,
            )
            # ROUTING_STRATEGY_ADAPTIVE: enter compiled graph
            return await self._run_adaptive(input, started_at, config)

        # ROUTING_STRATEGY_ALL: fallthrough
        logger.info(
            LOG_SUPERVISOR_ROUTING_DECISION,
            routing_strategy=ROUTING_STRATEGY_ALL,
        )
        return await self._run_all(input, started_at)

    async def _run_forced(
        self, input: "SupervisorInput", started_at: datetime
    ) -> AgentOutput:
        """Run exactly one selected workflow."""
        workflow = self._workflow_registry.get_enabled(input.selected_workflow)
        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        try:
            workflow_input = AgentInput(
                messages=input.messages,
                thread_id=input.thread_id,
                trace_id=input.trace_id,
                context=input.context,
            )
            workflow_output = await workflow.invoke(workflow_input)
            execution_record = WorkflowExecutionRecord(
                workflow_name=input.selected_workflow,
                status=STATUS_SUCCESS,
                output=workflow_output.result.model_dump() if workflow_output.result else None,
                duration_ms=duration_ms,
            )
        except Exception as e:
            execution_record = WorkflowExecutionRecord(
                workflow_name=input.selected_workflow,
                status=STATUS_ERROR,
                error=str(e),
                duration_ms=duration_ms,
            )

        result = SupervisorResult(
            routing_strategy=ROUTING_STRATEGY_FORCED,
            workflows_selected=[input.selected_workflow],
            workflow_mode=input.workflow_mode,
            workflow_executions=[execution_record],
            routing_rationale=f"Forced routing to {input.selected_workflow}.",
        )

        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=input.messages,
            result=result,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    async def _run_ordered_sequential(
        self, input: "SupervisorInput", started_at: datetime
    ) -> AgentOutput:
        """Run workflow_names in order, sequentially."""
        executions = []
        for workflow_name in input.workflow_names:
            try:
                workflow = self._workflow_registry.get_enabled(workflow_name)
                workflow_input = AgentInput(
                    messages=input.messages,
                    thread_id=input.thread_id,
                    trace_id=input.trace_id,
                    context=input.context,
                )
                workflow_output = await workflow.invoke(workflow_input)
                execution_record = WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_SUCCESS,
                    output=workflow_output.result.model_dump() if workflow_output.result else None,
                    duration_ms=workflow_output.duration_ms,
                )
            except Exception as e:
                execution_record = WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_ERROR,
                    error=str(e),
                    duration_ms=0,
                )
            executions.append(execution_record)

        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        result = SupervisorResult(
            routing_strategy=ROUTING_STRATEGY_ORDERED,
            workflows_selected=input.workflow_names,
            workflow_mode=input.workflow_mode,
            workflow_executions=executions,
            routing_rationale=f"Running {len(input.workflow_names)} workflows sequentially.",
        )

        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=input.messages,
            result=result,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    async def _run_ordered_parallel(
        self, input: "SupervisorInput", started_at: datetime
    ) -> AgentOutput:
        """Run workflow_names in parallel via asyncio.gather."""

        async def run_one_workflow(workflow_name: str) -> WorkflowExecutionRecord:
            try:
                workflow = self._workflow_registry.get_enabled(workflow_name)
                workflow_input = AgentInput(
                    messages=input.messages,
                    thread_id=input.thread_id,
                    trace_id=input.trace_id,
                    context=input.context,
                )
                workflow_output = await workflow.invoke(workflow_input)
                return WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_SUCCESS,
                    output=workflow_output.result.model_dump() if workflow_output.result else None,
                    duration_ms=workflow_output.duration_ms,
                )
            except Exception as e:
                return WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_ERROR,
                    error=str(e),
                    duration_ms=0,
                )

        executions = await asyncio.gather(
            *[run_one_workflow(wf_name) for wf_name in input.workflow_names]
        )

        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        result = SupervisorResult(
            routing_strategy=ROUTING_STRATEGY_ORDERED,
            workflows_selected=input.workflow_names,
            workflow_mode=input.workflow_mode,
            workflow_executions=executions,
            routing_rationale=f"Running {len(input.workflow_names)} workflows in parallel.",
        )

        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=input.messages,
            result=result,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    async def _run_adaptive(
        self, input: "SupervisorInput", started_at: datetime, config: dict[str, Any] | None = None
    ) -> AgentOutput:
        """
        Enter the compiled graph; the LLM calls run_workflow_* tools.
        Uses the parent BaseAgent.invoke() logic.
        """
        agent_input = AgentInput(
            messages=input.messages,
            thread_id=input.thread_id,
            trace_id=input.trace_id,
            context=input.context,
        )

        # Call parent invoke (which enters the compiled graph)
        output = await super().invoke(agent_input, config)

        # Convert AgentOutput.result (which should be something the LLM produced)
        # to SupervisorResult structure
        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        # Wrap the output in a SupervisorResult
        result = SupervisorResult(
            routing_strategy=ROUTING_STRATEGY_ADAPTIVE,
            workflows_selected=[],
            workflow_mode=input.workflow_mode,
            workflow_executions=[],
            routing_rationale="LLM-driven routing decision.",
        )

        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=output.messages,
            result=result,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )

    async def _run_all(
        self, input: "SupervisorInput", started_at: datetime
    ) -> AgentOutput:
        """Run every registered, enabled workflow unconditionally."""
        enabled_workflows = self._workflow_registry.list_enabled()
        workflow_names = [wf.workflow_name for wf in enabled_workflows]

        async def run_one_workflow(workflow_name: str) -> WorkflowExecutionRecord:
            try:
                workflow = self._workflow_registry.get_enabled(workflow_name)
                workflow_input = AgentInput(
                    messages=input.messages,
                    thread_id=input.thread_id,
                    trace_id=input.trace_id,
                    context=input.context,
                )
                workflow_output = await workflow.invoke(workflow_input)
                return WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_SUCCESS,
                    output=workflow_output.result.model_dump() if workflow_output.result else None,
                    duration_ms=workflow_output.duration_ms,
                )
            except Exception as e:
                return WorkflowExecutionRecord(
                    workflow_name=workflow_name,
                    status=STATUS_ERROR,
                    error=str(e),
                    duration_ms=0,
                )

        executions = await asyncio.gather(
            *[run_one_workflow(wf_name) for wf_name in workflow_names]
        )

        completed_at = datetime.utcnow()
        duration_ms = int((completed_at - started_at).total_seconds() * 1000)

        result = SupervisorResult(
            routing_strategy=ROUTING_STRATEGY_ALL,
            workflows_selected=workflow_names,
            workflow_mode=input.workflow_mode,
            workflow_executions=executions,
            routing_rationale=f"Running all {len(workflow_names)} registered, enabled workflows.",
        )

        return AgentOutput(
            trace_id=input.trace_id,
            thread_id=input.thread_id,
            agent_name=self.agent_name,
            status=STATUS_SUCCESS,
            messages=input.messages,
            result=result,
            duration_ms=duration_ms,
            started_at=started_at,
            completed_at=completed_at,
        )
