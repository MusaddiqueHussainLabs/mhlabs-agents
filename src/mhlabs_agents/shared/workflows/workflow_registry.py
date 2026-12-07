from typing import TYPE_CHECKING
from langchain_core.tools import BaseTool

from mhlabs_agents.shared.constants import (
    ERR_WORKFLOW_DUPLICATE,
    ERR_WORKFLOW_NOT_FOUND,
    TOOL_TYPE_WORKFLOW,
)
from mhlabs_agents.shared.tools.shared_tool_registry import (
    SharedToolRegistry,
    ToolRegistration,
)
from mhlabs_agents.shared.db.repositories.workflow_repository import (
    WorkflowRepository,
)
from mhlabs_agents.shared.models.workflow_document import WorkflowDocument
from mhlabs_agents.shared.workflows.workflow_tool_adapter import (
    WorkflowToolAdapter,
)

if TYPE_CHECKING:
    from mhlabs_agents.shared.workflows.base_workflow import BaseWorkflow


class DuplicateWorkflowError(Exception):
    """Raised when attempting to register a workflow that already exists."""

    pass


class WorkflowNotFoundError(Exception):
    """Raised when a workflow is not found in the registry."""

    pass


class WorkflowRegistry:
    """Registry for BaseWorkflow instances and their tools."""

    def __init__(
        self,
        workflow_repository: WorkflowRepository,
        shared_tool_registry: SharedToolRegistry,
    ) -> None:
        self._workflows: dict[str, "BaseWorkflow"] = {}
        self._workflow_repository = workflow_repository
        self._shared_tool_registry = shared_tool_registry

    async def register(self, workflow: "BaseWorkflow") -> None:
        """
        Register a workflow.

        Stores the instance, wraps via WorkflowToolAdapter, registers the resulting
        tool in SharedToolRegistry with tool_type=TOOL_TYPE_WORKFLOW and
        source=workflow.workflow_name, and upserts a WorkflowDocument.

        Raises DuplicateWorkflowError if a workflow with the same name is already
        registered. Does not partially register on failure.
        """
        if workflow.workflow_name in self._workflows:
            raise DuplicateWorkflowError(
                ERR_WORKFLOW_DUPLICATE.format(name=workflow.workflow_name)
            )

        try:
            adapter = WorkflowToolAdapter(workflow)
            tool = adapter.as_tool()

            registration = ToolRegistration(
                name=tool.name,
                tool_type=TOOL_TYPE_WORKFLOW,
                tool=tool,
                description=workflow.description,
                source=workflow.workflow_name,
            )

            self._shared_tool_registry.register(registration)

            doc = WorkflowDocument(
                workflow_name=workflow.workflow_name,
                display_name=workflow.workflow_name,
                description=workflow.description,
            )
            await self._workflow_repository.upsert(doc)

            self._workflows[workflow.workflow_name] = workflow

        except Exception:
            raise

    async def disable(self, name: str, actor: str) -> None:
        """Disable a workflow in persistence and all runtime registries."""
        workflow = self.get(name)

        tool_registration = next(
            (
                registration
                for registration in self._shared_tool_registry.list_all()
                if registration.tool_type == TOOL_TYPE_WORKFLOW
                and registration.source == name
            ),
            None,
        )

        await self._workflow_repository.disable(name, actor)

        workflow._definition.enabled = False

        if tool_registration is not None:
            self._shared_tool_registry.disable(tool_registration.name)

    def get(self, name: str) -> "BaseWorkflow":
        """
        Get a workflow by name.

        Raises WorkflowNotFoundError if not found.
        """
        if name not in self._workflows:
            raise WorkflowNotFoundError(
                ERR_WORKFLOW_NOT_FOUND.format(name=name)
            )
        return self._workflows[name]

    def get_enabled(self, name: str) -> "BaseWorkflow":
        """Get an enabled workflow by name.

        Raises WorkflowNotFoundError if the workflow is missing or disabled.
        """
        workflow = self.get(name)

        if not workflow._definition.enabled:
            raise WorkflowNotFoundError(
                ERR_WORKFLOW_NOT_FOUND.format(name=name)
            )

        return workflow

    def list_all(self) -> list["BaseWorkflow"]:
        """List all registered workflows."""
        return list(self._workflows.values())

    def list_enabled(self) -> list["BaseWorkflow"]:
        """
        List all registered, enabled workflows.

        Filters on workflow._definition.enabled.
        """
        return [wf for wf in self._workflows.values() if wf._definition.enabled]

    def get_as_tools(self) -> list[BaseTool]:
        """
        Get all workflow tools.

        Delegates to shared_tool_registry.get_workflow_tools().
        """
        return self._shared_tool_registry.get_workflow_tools()
