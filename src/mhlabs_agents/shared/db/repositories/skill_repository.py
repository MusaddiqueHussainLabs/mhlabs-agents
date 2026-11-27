from __future__ import annotations

import re
from typing import Any

from mhlabs_agents.shared.constants import (
    ERR_SKILL_DUPLICATE,
    ERR_SKILL_IS_BUILTIN,
    ERR_SKILL_TOOL_CODE_BLOCKED,
    ERR_SKILL_TOOL_CODE_TOO_LONG,
    ERR_SKILL_VERSION_NOT_FOUND,
    SKILL_ACTION_CREATE,
    SKILL_ACTION_DELETE,
    SKILL_ACTION_DISABLE,
    SKILL_ACTION_ENABLE,
    SKILL_ACTION_ROLLBACK,
    SKILL_ACTION_UPDATE,
    SKILL_TOOL_CODE_BLOCKED_CALLS,
    SKILL_TOOL_CODE_BLOCKED_IMPORTS,
    SKILL_TOOL_CODE_MAX_LENGTH,
)
from mhlabs_agents.shared.db.repositories.audit_repository import AuditRepository
from mhlabs_agents.shared.models.skill_document import SkillDocument
from mhlabs_agents.shared.models.skill_version_document import SkillVersionDocument


class SkillDuplicateError(Exception):
    """Raised when attempting to create a skill with a duplicate (name, agent_name) pair."""

    pass


class SkillIsBuiltinError(Exception):
    """Raised when attempting to hard-delete a builtin skill."""

    pass


class SkillVersionNotFoundError(Exception):
    """Raised when attempting to rollback to a version that doesn't exist."""

    pass


class SkillToolCodeTooLongError(Exception):
    """Raised when skill tool_code exceeds the maximum allowed length."""

    pass


class SkillToolCodeBlockedError(Exception):
    """Raised when skill tool_code contains blocked imports or calls."""

    pass


class SkillRepository:
    def __init__(self, audit_repository: AuditRepository) -> None:
        self._audit = audit_repository

    def _validate_tool_code(self, tool_code: str | None, skill_name: str) -> None:
        """
        Static pre-filter for tool_code: check length and banned imports/calls.
        This runs before any RestrictedPython compilation (§11, §12).
        Raises SkillToolCodeTooLongError or SkillToolCodeBlockedError on violation.
        """
        if tool_code is None:
            return

        if len(tool_code) > SKILL_TOOL_CODE_MAX_LENGTH:
            raise SkillToolCodeTooLongError(
                ERR_SKILL_TOOL_CODE_TOO_LONG.format(
                    name=skill_name, max_length=SKILL_TOOL_CODE_MAX_LENGTH
                )
            )

        for blocked_import in SKILL_TOOL_CODE_BLOCKED_IMPORTS:
            import_patterns = [
                rf"^\s*import\s+{re.escape(blocked_import)}\b",
                rf"^\s*from\s+{re.escape(blocked_import)}\s+import",
            ]
            for pattern in import_patterns:
                if re.search(pattern, tool_code, re.MULTILINE):
                    raise SkillToolCodeBlockedError(
                        ERR_SKILL_TOOL_CODE_BLOCKED.format(name=skill_name, token=blocked_import)
                    )

        for blocked_call in SKILL_TOOL_CODE_BLOCKED_CALLS:
            call_pattern = rf"{re.escape(blocked_call)}\s*\("
            if re.search(call_pattern, tool_code):
                raise SkillToolCodeBlockedError(
                    ERR_SKILL_TOOL_CODE_BLOCKED.format(name=skill_name, token=blocked_call)
                )

    async def create(self, skill: SkillDocument, actor: str) -> SkillDocument:
        """
        Insert a new SkillDocument. Raises SkillDuplicateError if a skill
        with the same (name, agent_name) already exists. Writes an audit_logs entry.
        """
        self._validate_tool_code(skill.tool_code, skill.name)

        existing = await SkillDocument.find_one(
            SkillDocument.name == skill.name,
            SkillDocument.agent_name == skill.agent_name,
        )
        if existing:
            raise SkillDuplicateError(
                ERR_SKILL_DUPLICATE.format(name=skill.name, agent=skill.agent_name)
            )

        skill.created_by = actor
        skill.updated_by = actor
        await skill.insert()

        await self._audit.log_crud(
            actor=actor,
            action=SKILL_ACTION_CREATE,
            resource_type="skill",
            resource_id=str(skill.id),
            after=skill.model_dump(mode="json"),
        )

        return skill

    async def get(self, skill_id: str) -> SkillDocument | None:
        """Fetch by Mongo _id — the stable identity used across renames."""
        from bson import ObjectId

        try:
            oid = ObjectId(skill_id)
        except Exception:
            return None
        return await SkillDocument.get(oid)

    async def get_by_name(self, name: str, agent_name: str) -> SkillDocument | None:
        """Fetch by the (name, agent_name) natural key."""
        return await SkillDocument.find_one(
            SkillDocument.name == name,
            SkillDocument.agent_name == agent_name,
        )

    async def list(
        self,
        agent_name: str | None = None,
        enabled_only: bool = False,
        skip: int = 0,
        limit: int = 50,
    ) -> list[SkillDocument]:
        """
        Paginated listing with optional filters.
        """
        query = []

        if agent_name is not None:
            query.append(SkillDocument.agent_name == agent_name)

        if enabled_only:
            query.append(SkillDocument.enabled == True)

        if query:
            return await SkillDocument.find(*query).skip(skip).limit(limit).to_list()
        else:
            return await SkillDocument.find_all().skip(skip).limit(limit).to_list()

    async def update(
        self,
        skill_id: str,
        updates: dict[str, Any],
        actor: str,
        change_summary: str | None = None,
    ) -> SkillDocument:
        """
        1. Snapshot the current SkillDocument into a new SkillVersionDocument.
        2. Apply updates, bump version, set updated_at and updated_by.
        3. Write an audit_logs entry with before/after.
        """
        from datetime import datetime

        current = await self.get(skill_id)
        if not current:
            raise ValueError(f"Skill {skill_id} not found")

        if "tool_code" in updates:
            self._validate_tool_code(updates["tool_code"], current.name)

        before_dict = current.model_dump(mode="json")

        new_version = current.version + 1
        snapshot = SkillVersionDocument(
            skill_id=str(current.id),
            skill_name=current.name,
            version=current.version,
            snapshot=before_dict,
            change_summary=change_summary,
            changed_by=actor,
        )
        await snapshot.insert()

        updates_to_apply = updates.copy()
        updates_to_apply["version"] = new_version
        updates_to_apply["updated_at"] = datetime.utcnow()
        updates_to_apply["updated_by"] = actor

        await SkillDocument.find(SkillDocument.id == current.id).update(
            {"$set": updates_to_apply}
        )

        updated = await self.get(skill_id)
        if not updated:
            raise ValueError(f"Failed to update skill {skill_id}")

        after_dict = updated.model_dump(mode="json")

        await self._audit.log_crud(
            actor=actor,
            action=SKILL_ACTION_UPDATE,
            resource_type="skill",
            resource_id=str(current.id),
            before=before_dict,
            after=after_dict,
            metadata={"change_summary": change_summary} if change_summary else {},
        )

        return updated

    async def delete(self, skill_id: str, actor: str, soft: bool = True) -> None:
        """
        Delete a skill. Raises SkillIsBuiltinError if is_builtin=True.
        Soft delete sets enabled=False; hard delete removes the document.
        """
        skill = await self.get(skill_id)
        if not skill:
            raise ValueError(f"Skill {skill_id} not found")

        if skill.is_builtin and soft is False:
            raise SkillIsBuiltinError(
                ERR_SKILL_IS_BUILTIN.format(name=skill.name)
            )

        before_dict = skill.model_dump(mode="json")

        if soft:
            await SkillDocument.find(SkillDocument.id == skill.id).update(
                {"$set": {"enabled": False}}
            )
            after_dict = before_dict.copy()
            after_dict["enabled"] = False
        else:
            await skill.delete()
            after_dict = None

        await self._audit.log_crud(
            actor=actor,
            action=SKILL_ACTION_DELETE,
            resource_type="skill",
            resource_id=str(skill.id),
            before=before_dict,
            after=after_dict,
        )

    async def toggle_enabled(self, skill_id: str, enabled: bool, actor: str) -> None:
        """
        Enable or disable a skill. Writes audit_logs with the appropriate action.
        """
        skill = await self.get(skill_id)
        if not skill:
            raise ValueError(f"Skill {skill_id} not found")

        before_dict = skill.model_dump(mode="json")

        await SkillDocument.find(SkillDocument.id == skill.id).update(
            {"$set": {"enabled": enabled}}
        )

        action = SKILL_ACTION_ENABLE if enabled else SKILL_ACTION_DISABLE

        after_dict = before_dict.copy()
        after_dict["enabled"] = enabled

        await self._audit.log_crud(
            actor=actor,
            action=action,
            resource_type="skill",
            resource_id=str(skill.id),
            before=before_dict,
            after=after_dict,
        )

    async def enable(self, skill_id: str, actor: str) -> None:
        """Convenience wrapper: toggle_enabled(skill_id, True, actor)."""
        await self.toggle_enabled(skill_id, True, actor)

    async def disable(self, skill_id: str, actor: str) -> None:
        """Convenience wrapper: toggle_enabled(skill_id, False, actor)."""
        await self.toggle_enabled(skill_id, False, actor)

    async def list_versions(self, skill_id: str) -> list[SkillVersionDocument]:
        """All SkillVersionDocument snapshots for this skill, newest first."""
        return (
            await SkillVersionDocument.find(SkillVersionDocument.skill_id == skill_id)
            .sort(-SkillVersionDocument.version)
            .to_list()
        )

    async def rollback_to_version(self, skill_id: str, version: int, actor: str) -> SkillDocument:
        """
        Rollback to a specific version. Snapshots the CURRENT state first (so rollback is
        reversible), then overwrites from the snapshot.
        """
        current = await self.get(skill_id)
        if not current:
            raise ValueError(f"Skill {skill_id} not found")

        version_snapshot = await SkillVersionDocument.find_one(
            SkillVersionDocument.skill_id == skill_id,
            SkillVersionDocument.version == version,
        )
        if not version_snapshot:
            raise SkillVersionNotFoundError(
                ERR_SKILL_VERSION_NOT_FOUND.format(name=current.name, version=version)
            )

        before_dict = current.model_dump(mode="json")

        new_version = current.version + 1
        snapshot = SkillVersionDocument(
            skill_id=skill_id,
            skill_name=current.name,
            version=current.version,
            snapshot=before_dict,
            change_summary=f"Rollback to version {version}",
            changed_by=actor,
        )
        await snapshot.insert()

        restored_data = version_snapshot.snapshot.copy()
        restored_data["version"] = new_version
        restored_data["updated_by"] = actor

        await SkillDocument.find(SkillDocument.id == current.id).update(
            {"$set": restored_data}
        )

        updated = await self.get(skill_id)
        if not updated:
            raise ValueError(f"Failed to rollback skill {skill_id}")

        after_dict = updated.model_dump(mode="json")

        await self._audit.log_crud(
            actor=actor,
            action=SKILL_ACTION_ROLLBACK,
            resource_type="skill",
            resource_id=str(current.id),
            before=before_dict,
            after=after_dict,
            metadata={"rolled_back_to_version": version},
        )

        return updated

    async def invalidate_doc_cache(self, skill_id: str, doc_loader: Any) -> None:
        """
        Explicitly evict this skill's cached SKILL.md content from doc_loader
        ahead of its natural doc_cache_ttl_seconds expiry.
        """
        doc_loader.invalidate(skill_id)
