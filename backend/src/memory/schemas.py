import uuid
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List

from pydantic import BaseModel, Field


class MemoryType(str, Enum):
    EPISODIC = "episodic"      # what happened on a past task
    SEMANTIC = "semantic"      # general facts / concepts
    PROCEDURAL = "procedural"  # reusable strategies / workflows


class MemoryRecord(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    memory_type: MemoryType
    content: str
    user_id: str = "default"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class RetrievedContext(BaseModel):
    """Memory text ready for a prompt, plus the ids used (for usage tracking)."""
    text: str = ""
    memory_ids: List[str] = Field(default_factory=list)
