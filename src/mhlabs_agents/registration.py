"""
Declarative registration of consumer-defined agents and workflows.

    runtime = await create_runtime(
        Settings(),
        agents=[AgentSpec(name="summarizer", description="...", system_prompt="...")],
        workflows=[WorkflowSpec(name="pipeline", description="...", agents=["summarizer"])],
        include_examples=False,
    )
"""
from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from langchain_core.tools import BaseTool
from pydantic import BaseModel

from mhlabs_agents.shared.constants import (
    AGENT_EXAMPLE_RESEARCH,
    AGENT_EXAMPLE_WRITER,
    AGENT_SUPERVISOR,
    WORKFLOW_EXAMPLE,
)

if TYPE_CHECKING:
    from mhlabs_agents.shared.agents.base_agent import BaseAgent
    from mhlabs_agents.shared.models.agent_config_document import LLMConfig
    from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow

NAME_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")
RESERVED_AGENT_NAMES = frozenset({AGENT_SUPERVISOR})
EXAMPLE_AGENT_NAMES = frozenset({AGENT_EXAMPLE_RESEARCH, AGENT_EXAMPLE_WRITER})
EXAMPLE_WORKFLOW_NAMES = frozenset({WORKFLOW_EXAMPLE})


class RegistrationError(Exception):
    """Raised before any resource is opened when AgentSpec/WorkflowSpec declarations are invalid."""


@dataclass
class AgentSpec:
    name: str
    description: str
    system_prompt: str
    result_model: type[BaseModel] | None = None
    tools: Sequence[BaseTool] = field(default_factory=tuple)
    agent_class: type[BaseAgent] | None = None
    display_name: str = ""
    llm: LLMConfig | None = None
    streaming: bool = True
    max_tokens: int = 4096
    invocation_timeout_seconds: int = 120
    graph_recursion_limit: int = 25
    update_existing: bool = False


@dataclass
class WorkflowSpec:
    name: str
    description: str
    agents: Sequence[str]
    display_name: str = ""
    workflow_class: type[BaseWorkflow] | None = None
    update_existing: bool = False


def validate_specs(
    agents: Sequence[AgentSpec],
    workflows: Sequence[WorkflowSpec],
    include_examples: bool = True,
) -> None:
    """Raise one RegistrationError listing every problem found (nothing is opened yet)."""
    problems: list[str] = []
    reserved_agents = set(RESERVED_AGENT_NAMES) | (set(EXAMPLE_AGENT_NAMES) if include_examples else set())
    reserved_workflows = set(EXAMPLE_WORKFLOW_NAMES) if include_examples else set()

    seen_agents: set[str] = set()
    for spec in agents:
        if not isinstance(spec, AgentSpec):
            problems.append(f"agents must contain AgentSpec objects, got {type(spec).__name__}")
            continue
        if not NAME_PATTERN.match(spec.name or ""):
            problems.append(f"agent name {spec.name!r} must match [a-z][a-z0-9_]* (it is used in tool names)")
        if spec.name in seen_agents:
            problems.append(f"duplicate agent name {spec.name!r}")
        if spec.name in reserved_agents:
            problems.append(f"agent name {spec.name!r} is reserved by a built-in agent")
        seen_agents.add(spec.name)
        if not spec.description.strip():
            problems.append(f"agent {spec.name!r}: description is empty")
        if not spec.system_prompt.strip():
            problems.append(f"agent {spec.name!r}: system_prompt is empty")
        if spec.result_model is not None and not (
            isinstance(spec.result_model, type) and issubclass(spec.result_model, BaseModel)
        ):
            problems.append(f"agent {spec.name!r}: result_model must be a pydantic BaseModel subclass")
        for tool in spec.tools:
            if not isinstance(tool, BaseTool):
                problems.append(f"agent {spec.name!r}: tools must be LangChain tools (use @tool), got {type(tool).__name__}")
        if spec.agent_class is not None and spec.tools:
            problems.append(f"agent {spec.name!r}: tools are only used by GenericAgent; give them to your agent_class instead")

    known_agents = seen_agents | (set(EXAMPLE_AGENT_NAMES) if include_examples else set())
    seen_workflows: set[str] = set()
    for wf in workflows:
        if not isinstance(wf, WorkflowSpec):
            problems.append(f"workflows must contain WorkflowSpec objects, got {type(wf).__name__}")
            continue
        if not NAME_PATTERN.match(wf.name or ""):
            problems.append(f"workflow name {wf.name!r} must match [a-z][a-z0-9_]* (it becomes run_workflow_<name>)")
        if wf.name in seen_workflows:
            problems.append(f"duplicate workflow name {wf.name!r}")
        if wf.name in reserved_workflows:
            problems.append(f"workflow name {wf.name!r} is reserved by a built-in workflow")
        seen_workflows.add(wf.name)
        if not wf.description.strip():
            problems.append(f"workflow {wf.name!r}: description is empty")
        if not list(wf.agents):
            problems.append(f"workflow {wf.name!r}: agents is empty")
        for agent_name in wf.agents:
            if agent_name not in known_agents:
                problems.append(
                    f"workflow {wf.name!r}: unknown agent {agent_name!r} (known: {sorted(known_agents) or 'none'})"
                )
    if problems:
        raise RegistrationError("Invalid agent/workflow registration:\n  - " + "\n  - ".join(problems))
