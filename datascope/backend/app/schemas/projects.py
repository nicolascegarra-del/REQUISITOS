import uuid
from typing import Optional
from datetime import datetime

from pydantic import BaseModel, Field

from app.models.project import ProjectType, ProjectStatus


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=255)
    type: ProjectType
    description: str = Field(default="", max_length=2000)
    template_id: Optional[uuid.UUID] = None


class ProjectUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=255)
    description: Optional[str] = Field(default=None, max_length=2000)
    status: Optional[ProjectStatus] = None


class ProjectResponse(BaseModel):
    id: uuid.UUID
    name: str
    type: ProjectType
    description: str
    status: ProjectStatus
    owner_id: uuid.UUID
    client_id: Optional[uuid.UUID] = None
    template_id: Optional[uuid.UUID] = None
    created_at: datetime

    model_config = {"from_attributes": True}
