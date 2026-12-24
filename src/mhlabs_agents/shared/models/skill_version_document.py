from datetime import datetime
from typing import Annotated, Any

from beanie import Document, Indexed
from pymongo import ASCENDING, DESCENDING
from pymongo.collection import IndexModel
from pydantic import Field


class SkillVersionDocument(Document):
    skill_id: Annotated[str, Indexed()]
    skill_name: Annotated[str, Indexed()]
    version: int
    snapshot: dict[str, Any]
    change_summary: str | None = None
    changed_by: str | None = None
    changed_at: datetime = Field(default_factory=datetime.utcnow)

    class Settings:
        name = "skill_versions"
        indexes = [
            IndexModel([("skill_id", ASCENDING), ("version", DESCENDING)], unique=True),
            IndexModel([("skill_name", ASCENDING)]),
            IndexModel([("changed_at", DESCENDING)]),
        ]
