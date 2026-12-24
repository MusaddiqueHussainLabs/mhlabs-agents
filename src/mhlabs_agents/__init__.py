"""
mhlabs_agents — a multi-agent framework (LangGraph + MCP + MongoDB) with pluggable LLM, secrets,
storage and observability backends.

Quick start::

    import asyncio
    from mhlabs_agents import AgentSpec, Settings, create_runtime

    async def main():
        spec = AgentSpec(name="helper", description="Answers questions", system_prompt="Be concise.")
        async with await create_runtime(Settings(), agents=[spec], include_examples=False) as rt:
            print((await rt.run_agent("helper", "What is 2+2?")).result)

    asyncio.run(main())

Public names are imported lazily, so ``import mhlabs_agents`` itself is cheap.
"""
from importlib import import_module
from importlib.metadata import PackageNotFoundError, version as _version

try:
    __version__ = _version("mhlabs_agents")
except PackageNotFoundError:  # running from a source checkout that is not installed
    __version__ = "0.0.0+local"

_LAZY: dict[str, tuple[str, str]] = {
    "Settings": ("mhlabs_agents.shared.config.settings", "Settings"),
    "create_runtime": ("mhlabs_agents.factory", "create_runtime"),
    "create_full_system": ("mhlabs_agents.factory", "create_full_system"),
    "SystemRuntime": ("mhlabs_agents.factory", "SystemRuntime"),
    "AgentSpec": ("mhlabs_agents.registration", "AgentSpec"),
    "WorkflowSpec": ("mhlabs_agents.registration", "WorkflowSpec"),
    "RegistrationError": ("mhlabs_agents.registration", "RegistrationError"),
    "LLMConfig": ("mhlabs_agents.shared.models.agent_config_document", "LLMConfig"),
    "BaseAgent": ("mhlabs_agents.shared.agents.base_agent", "BaseAgent"),
    "BaseWorkflow": ("mhlabs_agents.shared.workflows.base_workflow", "BaseWorkflow"),
    "BaseSkill": ("mhlabs_agents.shared.skills.base_skill", "BaseSkill"),
    "AgentInput": ("mhlabs_agents.shared.models.pydantic_io", "AgentInput"),
    "AgentOutput": ("mhlabs_agents.shared.models.pydantic_io", "AgentOutput"),
    "AgentTextResult": ("mhlabs_agents.shared.models.pydantic_io", "AgentTextResult"),
    "SupervisorInput": ("mhlabs_agents.shared.models.pydantic_io", "SupervisorInput"),
    "WorkflowResult": ("mhlabs_agents.shared.models.pydantic_io", "WorkflowResult"),
}

__all__ = ["__version__", *_LAZY]


def __getattr__(name: str):
    if name in _LAZY:
        module, attr = _LAZY[name]
        value = getattr(import_module(module), attr)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'mhlabs_agents' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*globals(), *_LAZY])
