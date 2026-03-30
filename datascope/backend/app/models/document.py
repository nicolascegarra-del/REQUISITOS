import uuid
from datetime import datetime
from typing import Any, Optional
from enum import Enum as PyEnum

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class DocumentStatus(str, PyEnum):
    draft = "draft"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"


class SectionStatus(str, PyEnum):
    pending = "pending"
    approved = "approved"
    needs_revision = "needs_revision"


class RequirementDocument(Base, TimestampMixin):
    """
    Cada versión es inmutable una vez generada.
    Solo el analista puede crear nueva versión. El cliente solo comenta y aprueba/rechaza.
    """
    __tablename__ = "requirement_documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    answers_json: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    generated_doc_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON, nullable=True)
    generated_doc_url: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    status: Mapped[DocumentStatus] = mapped_column(
        Enum(DocumentStatus, name="documentstatus"),
        nullable=False, default=DocumentStatus.draft,
    )
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    change_summary: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    approved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    approved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    approved_by_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    approved_ip: Mapped[Optional[str]] = mapped_column(String(45), nullable=True)
    created_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False,
    )

    # Relaciones
    project: Mapped["Project"] = relationship("Project")
    sections: Mapped[list["DocumentSection"]] = relationship(
        "DocumentSection", back_populates="document", cascade="all, delete-orphan"
    )
    comments: Mapped[list["DocumentComment"]] = relationship(
        "DocumentComment", back_populates="document", cascade="all, delete-orphan"
    )
    images: Mapped[list["ReferenceImage"]] = relationship("ReferenceImage", back_populates="document")

    def __repr__(self) -> str:
        return f"<RequirementDocument project={self.project_id} v{self.version} {self.status}>"


class DocumentSection(Base):
    """Estado por sección. El cliente puede aprobar/rechazar secciones individualmente."""
    __tablename__ = "document_sections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("requirement_documents.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    section_key: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[SectionStatus] = mapped_column(
        Enum(SectionStatus, name="sectionstatus"),
        nullable=False, default=SectionStatus.pending,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False,
    )

    document: Mapped["RequirementDocument"] = relationship("RequirementDocument", back_populates="sections")

    def __repr__(self) -> str:
        return f"<DocumentSection {self.section_key} {self.status}>"


class DocumentComment(Base, TimestampMixin):
    """Hilos de comentarios por sección. Los comentarios resueltos se archivan, no se borran."""
    __tablename__ = "document_comments"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("requirement_documents.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    section_key: Mapped[str] = mapped_column(String(100), nullable=False)
    author_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    content: Mapped[str] = mapped_column(Text, nullable=False)
    parent_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("document_comments.id", ondelete="SET NULL"), nullable=True,
    )
    is_resolved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    resolved_by_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    document: Mapped["RequirementDocument"] = relationship("RequirementDocument", back_populates="comments")
    author: Mapped[Optional["User"]] = relationship("User", foreign_keys=[author_id])
    replies: Mapped[list["DocumentComment"]] = relationship(
        "DocumentComment", foreign_keys=[parent_id],
    )

    def __repr__(self) -> str:
        return f"<DocumentComment section={self.section_key} resolved={self.is_resolved}>"


class ReferenceImage(Base, TimestampMixin):
    """Imágenes subidas en Fase 6 del wizard. Almacenadas en MinIO."""
    __tablename__ = "reference_images"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    document_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        UUID(as_uuid=True), ForeignKey("requirement_documents.id", ondelete="SET NULL"), nullable=True,
    )
    uploaded_by_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True,
    )
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(1000), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    document: Mapped[Optional["RequirementDocument"]] = relationship(
        "RequirementDocument", back_populates="images"
    )
    uploaded_by: Mapped[Optional["User"]] = relationship("User", foreign_keys=[uploaded_by_id])

    def __repr__(self) -> str:
        return f"<ReferenceImage {self.filename} project={self.project_id}>"


class WizardStep(Base):
    """Pasos y preguntas del wizard por tipo de proyecto. Gestionados via seed."""
    __tablename__ = "wizard_steps"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    step_order: Mapped[int] = mapped_column(Integer, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str] = mapped_column(String(1000), nullable=False, default="")
    questions_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    def __repr__(self) -> str:
        return f"<WizardStep {self.project_type} step={self.step_order} {self.title}>"
