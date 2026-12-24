from mhlabs_agents.shared.models.audit_log_document import AuditLogDocument


class AuditRepository:
    async def log_crud(
        self,
        actor: str,
        action: str,
        resource_type: str,
        resource_id: str,
        before: dict | None = None,
        after: dict | None = None,
        metadata: dict | None = None,
    ) -> AuditLogDocument:
        """
        Path (b): CRUD audit — write audit log for a resource mutation.

        Used by SkillRepository, ConfigRepository, WorkflowRepository, etc.
        to log every create, update, delete, enable, disable, rollback operation.

        Returns the persisted AuditLogDocument so callers can reference its _id if needed.
        """
        entry = AuditLogDocument(
            actor=actor,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            before=before,
            after=after,
            metadata=metadata or {},
        )
        await entry.insert()
        return entry

    async def log_invocation(
        self,
        agent_name: str,
        trace_id: str,
        thread_id: str,
        request_type: str,
        status: str,
        duration_ms: int,
        skill_names_called: list[str] | None = None,
        tool_calls_made: int = 0,
        messages_count: int = 0,
        error_type: str | None = None,
        error_message: str | None = None,
        invocation_id: str | None = None,
        agent_version: str | None = None,
        package_version: str | None = None,
        llm_model: str | None = None,
        environment: str | None = None,
    ) -> AuditLogDocument:
        """
        Path (a): invocation audit — write audit log for agent/workflow invocation.

        Used by BaseAgent.invoke()/BaseWorkflow.invoke() on every call to track
        performance, skill usage, errors, and compliance/debugging info.

        Returns the persisted AuditLogDocument so callers can reference its _id if needed.
        """
        entry = AuditLogDocument(
            invocation_id=invocation_id,
            trace_id=trace_id,
            thread_id=thread_id,
            agent_name=agent_name,
            request_type=request_type,
            skill_names_called=skill_names_called or [],
            tool_calls_made=tool_calls_made,
            messages_count=messages_count,
            status=status,
            error_type=error_type,
            error_message=error_message,
            duration_ms=duration_ms,
            agent_version=agent_version,
            package_version=package_version,
            llm_model=llm_model,
            environment=environment,
        )
        await entry.insert()
        return entry

    async def list_for_resource(
        self, resource_type: str, resource_id: str
    ) -> list[AuditLogDocument]:
        """
        List all audit logs for a specific resource (CRUD path).

        Query: resource_type=X AND resource_id=Y, ordered by created_at descending.
        """
        return (
            await AuditLogDocument.find(
                AuditLogDocument.resource_type == resource_type,
                AuditLogDocument.resource_id == resource_id,
            )
            .sort(-AuditLogDocument.created_at)
            .to_list()
        )

    async def list_for_thread(self, thread_id: str) -> list[AuditLogDocument]:
        """
        List all audit logs for a thread (both CRUD and invocation paths).

        Query: thread_id=X, ordered by created_at descending.
        Useful for compliance/debugging — shows all mutations + invocations in a conversation.
        """
        return (
            await AuditLogDocument.find(AuditLogDocument.thread_id == thread_id)
            .sort(-AuditLogDocument.created_at)
            .to_list()
        )
