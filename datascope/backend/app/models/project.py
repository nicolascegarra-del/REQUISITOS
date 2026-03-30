import uuid
from datetime import datetime
from typing import Any, Optional
from enum import Enum as PyEnum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin, SoftDeleteMixin


class ProjectType(str, PyEnum):
    dashboard = "dashboard"
    pipeline = "pipeline"
    ml_model = "ml_model"
    integration = "integration"
    report = "report"


class ProjectStatus(str, PyEnum):
    draft = "draft"
    in_progress = "in_progress"
    pending_approval = "pending_approval"
    approved = "approved"
    closed = "closed"
    archived = "archived"


class ProjectTemplate(Base, TimestampMixin):
    __tablename__ = "project_templates"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    project_type: Mapped[str] = mapped_column(String(50), nullable=False)
    is_global: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    wizard_answers_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    lineage_template_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)

    # Relaciones
    projects: Mapped[list["Project"]] = relationship("Project", back_populates="template")

    def __repr__(self) -> str:
        return f"<ProjectTemplate {self.name} (global={self.is_global})>"


class Project(Base, TimestampMixin, SoftDeleteMixin):
    __tablename__ = "projects"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    type: Mapped[ProjectType] = mapped_column(
        Enum(ProjectType, name="projecttype"),
        nullable=False,
    )
    description: Mapped[str] = mapped_column(String(2000), nullable=False, default="")
    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    client_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    template_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("project_templates.id", ondelete="SET NULL"),
        nullable=True,
    )
    status: Mapped[ProjectStatus] = mapped_column(
        Enum(ProjectStatus, name="projectstatus"),
        nullable=False,
        default=ProjectStatus.draft,
    )

    # Relaciones
    owner: Mapped["User"] = relationship("User", foreign_keys=[owner_id])
    client: Mapped[Optional["User"]] = relationship("User", foreign_keys=[client_id])
    template: Mapped[Optional[ProjectTemplate]] = relationship("ProjectTemplate", back_populates="projects")

    def __repr__(self) -> str:
        return f"<Project {self.name} ({self.status})>"


class Invitation(Base, TimestampMixin):
    __tablename__ = "invitations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    token: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    # Relaciones
    project: Mapped["Project"] = relationship("Project")

    def __repr__(self) -> str:
        return f"<Invitation {self.email} → project={self.project_id}>"
