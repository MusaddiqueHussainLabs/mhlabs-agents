from __future__ import annotations

from typing import Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict

from ..constants import ACTIVITY_TYPE_MESSAGE


class ChannelAccount(BaseModel):
    id: str
    name: str | None = None
    role: str | None = None


class ConversationAccount(ChannelAccount):
    is_group: bool = False
    conversation_type: str | None = None
    tenant_id: str | None = None


class Attachment(BaseModel):
    content_type: str
    content_url: str | None = None
    content: dict[str, Any] | None = None
    name: str | None = None
    thumbnail_url: str | None = None


class Activity(BaseModel):
    """Canonical envelope for one message or event crossing any transport boundary."""
    type: str = ACTIVITY_TYPE_MESSAGE
    id: str
    timestamp: datetime
    from_: ChannelAccount = Field(alias="from")
    conversation: ConversationAccount
    text: str | None = None
    attachments: list[Attachment] = []
    entities: list[dict[str, Any]] = []
    channel_data: dict[str, Any] = {}
    value: dict[str, Any] | None = None
    name: str | None = None
    reply_to_id: str | None = None
    suggested_actions: dict[str, Any] | None = None
    model_config = ConfigDict(populate_by_name=True)


class ActivitySet(BaseModel):
    activities: list[Activity]
    watermark: str
