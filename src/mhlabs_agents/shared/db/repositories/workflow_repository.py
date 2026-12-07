from datetime import datetime

from mhlabs_agents.shared.constants import ERR_WORKFLOW_DELETE_BUILTIN
from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
from mhlabs_agents.shared.models.workflow_document import WorkflowDocument


class WorkflowIsBuiltinError(Exception):
    """Raised when attempting to delete a builtin workflow."""

    pass


class WorkflowRepository:
    def __init__(self, audit_repository: AuditRepository) -> None:
        self._audit = audit_repository

    async def upsert(self, workflow_doc: WorkflowDocument) -> WorkflowDocument:
        """
        Insert or return existing WorkflowDocument.

        If a document with the same workflow_name already exists, returns it without updating.
        If not, inserts and returns the new document.

        Used by WorkflowRegistry.register() (US-035) AND by SeederService (US-017) — same
        "don't silently overwrite unless asked" contract as ConfigRepository.upsert().
        """
        existing = await self.get(workflow_doc.workflow_name)
        if existing:
            return existing

        await workflow_doc.insert()
        return workflow_doc

    async def update_definition(
        self,
        workflow_name: str,
        definition: dict,
        actor: str,
    ) -> WorkflowDocument:
        """Update a workflow definition and record the change."""
        workflow = await self.get(workflow_name)
        if not workflow:
            raise ValueError(f"Workflow {workflow_name} not found")

        before_dict = workflow.model_dump(mode="json")
        updated_at = datetime.utcnow()

        await WorkflowDocument.find(
            WorkflowDocument.workflow_name == workflow_name
        ).update(
            {
                "$set": {
                    "definition": definition,
                    "updated_at": updated_at,
                }
            }
        )

        workflow.definition = definition
        workflow.updated_at = updated_at

        await self._audit.log_crud(
            actor=actor,
            action="workflow.update_definition",
            resource_type="workflow",
            resource_id=str(workflow.id),
            before=before_dict,
            after=workflow.model_dump(mode="json"),
        )

        return workflow

    async def get(self, workflow_name: str) -> WorkflowDocument | None:
        """Fetch a WorkflowDocument by workflow_name."""
        return await WorkflowDocument.find_one(WorkflowDocument.workflow_name == workflow_name)

    async def list_all(self, enabled_only: bool = False) -> list[WorkflowDocument]:
        """
        List all WorkflowDocuments, optionally filtering to enabled only.

        Query: all if enabled_only=False, else only enabled=True.
        """
        if enabled_only:
            return await WorkflowDocument.find(WorkflowDocument.enabled == True).to_list()
        return await WorkflowDocument.find_all().to_list()

    async def disable(self, workflow_name: str, actor: str) -> None:
        """
        Disable a workflow without deleting it.

        Writes an audit_logs entry (resource_type="workflow").
        Builtin workflows can only be disabled, never deleted.
        """
        workflow = await self.get(workflow_name)
        if not workflow:
            raise ValueError(f"Workflow {workflow_name} not found")

        before_dict = workflow.model_dump(mode="json")

        await WorkflowDocument.find(WorkflowDocument.workflow_name == workflow_name).update(
            {"$set": {"enabled": False}}
        )

        after_dict = before_dict.copy()
        after_dict["enabled"] = False

        await self._audit.log_crud(
            actor=actor,
            action="workflow.disable",
            resource_type="workflow",
            resource_id=str(workflow.id),
            before=before_dict,
            after=after_dict,
        )

    async def delete(self, workflow_name: str, actor: str) -> None:
        """
        Delete a workflow.

        Raises WorkflowIsBuiltinError if is_builtin=True, since builtin workflows
        can only be disabled, never deleted (mirroring SkillRepository's rule).

        Writes an audit_logs entry (resource_type="workflow") on success.
        """
        workflow = await self.get(workflow_name)
        if not workflow:
            raise ValueError(f"Workflow {workflow_name} not found")

        if workflow.is_builtin:
            raise WorkflowIsBuiltinError(
                ERR_WORKFLOW_DELETE_BUILTIN.format(name=workflow.workflow_name)
            )

        before_dict = workflow.model_dump(mode="json")

        await workflow.delete()

        await self._audit.log_crud(
            actor=actor,
            action="workflow.delete",
            resource_type="workflow",
            resource_id=str(workflow.id),
            before=before_dict,
            after=None,
        )
