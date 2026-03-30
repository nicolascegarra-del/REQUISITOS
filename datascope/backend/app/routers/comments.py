"""
Endpoints de secciones y comentarios para documentos de requisitos.

Secciones:
  GET  /projects/{id}/documents/{doc_id}/sections
  PATCH /projects/{id}/documents/{doc_id}/sections/{key}

Comentarios:
  GET  /projects/{id}/documents/{doc_id}/comments
  POST /projects/{id}/documents/{doc_id}/comments
  PATCH /projects/{id}/documents/{doc_id}/comments/{comment_id}
  POST /projects/{id}/documents/{doc_id}/comments/{comment_id}/resolve
"""
import uuid
from datetime import datetime, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.document import (
    DocumentComment,
    DocumentSection,
    RequirementDocument,
    SectionStatus,
)
from app.models.project import Project
from app.models.user import User
from app.services.email_service import EmailService

router = APIRouter(tags=["comments"])
email_service = EmailService()


# ── Schemas ──────────────────────────────────────────────────────────────────

class SectionResponse(BaseModel):
    id: str
    section_key: str
    status: str
    updated_at: str

    model_config = {"from_attributes": True}


class SectionStatusBody(BaseModel):
    status: SectionStatus

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: SectionStatus) -> SectionStatus:
        if v not in (SectionStatus.approved, SectionStatus.needs_revision):
            raise ValueError("status must be 'approved' or 'needs_revision'")
        return v


class CommentResponse(BaseModel):
    id: str
    section_key: str
    content: str
    parent_id: Optional[str]
    is_resolved: bool
    resolved_at: Optional[str]
    author_id: Optional[str]
    author_name: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


class AddCommentBody(BaseModel):
    section_key: str
    content: str
    parent_id: Optional[uuid.UUID] = None

    @field_validator("content")
    @classmethod
    def content_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("content cannot be empty")
        return v.strip()


class EditCommentBody(BaseModel):
    content: str

    @field_validator("content")
    @classmethod
    def content_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("content cannot be empty")
        return v.strip()


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_project(project_id: uuid.UUID, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.owner), selectinload(Project.client))
        .where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    return project


def _check_project_access(project: Project, user: User) -> None:
    if (
        project.owner_id != user.id
        and project.client_id != user.id
        and user.role != "superadmin"
    ):
        raise HTTPException(status_code=403, detail="Sin acceso")


def _is_client(project: Project, user: User) -> bool:
    """True si el usuario es el cliente asignado al proyecto."""
    return project.client_id == user.id


def _is_owner(project: Project, user: User) -> bool:
    """True si el usuario es el owner (analista) del proyecto."""
    return project.owner_id == user.id


async def _get_document(
    doc_id: uuid.UUID, project_id: uuid.UUID, db: AsyncSession
) -> RequirementDocument:
    result = await db.execute(
        select(RequirementDocument).where(
            RequirementDocument.id == doc_id,
            RequirementDocument.project_id == project_id,
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")
    return doc


def _section_to_response(s: DocumentSection) -> SectionResponse:
    return SectionResponse(
        id=str(s.id),
        section_key=s.section_key,
        status=s.status,
        updated_at=s.updated_at.isoformat(),
    )


async def _comment_to_response(c: DocumentComment, db: AsyncSession) -> CommentResponse:
    author_name = None
    if c.author_id:
        result = await db.execute(select(User).where(User.id == c.author_id))
        author = result.scalar_one_or_none()
        author_name = author.name if author else None

    return CommentResponse(
        id=str(c.id),
        section_key=c.section_key,
        content=c.content,
        parent_id=str(c.parent_id) if c.parent_id else None,
        is_resolved=c.is_resolved,
        resolved_at=c.resolved_at.isoformat() if c.resolved_at else None,
        author_id=str(c.author_id) if c.author_id else None,
        author_name=author_name,
        created_at=c.created_at.isoformat(),
    )


# ── Secciones ────────────────────────────────────────────────────────────────

@router.get(
    "/projects/{project_id}/documents/{doc_id}/sections",
    response_model=list[SectionResponse],
    summary="Listar secciones del documento",
)
async def list_sections(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)
    await _get_document(doc_id, project_id, db)

    result = await db.execute(
        select(DocumentSection).where(DocumentSection.document_id == doc_id)
    )
    sections = result.scalars().all()
    return [_section_to_response(s) for s in sections]


@router.patch(
    "/projects/{project_id}/documents/{doc_id}/sections/{section_key}",
    response_model=SectionResponse,
    summary="Cambiar estado de una sección",
)
async def update_section_status(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    section_key: str,
    body: SectionStatusBody,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Solo el cliente o el owner del proyecto pueden cambiar el estado de la sección."""
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)

    if not _is_client(project, current_user) and not _is_owner(project, current_user):
        raise HTTPException(status_code=403, detail="Solo el cliente o el analista pueden cambiar el estado de la sección")

    await _get_document(doc_id, project_id, db)

    result = await db.execute(
        select(DocumentSection).where(
            DocumentSection.document_id == doc_id,
            DocumentSection.section_key == section_key,
        )
    )
    section = result.scalar_one_or_none()
    if section is None:
        raise HTTPException(status_code=404, detail="Sección no encontrada")

    section.status = body.status

    db.add(AuditLog(
        user_id=current_user.id,
        action="section.status_changed",
        resource_type="document_section",
        resource_id=section.id,
        metadata_={"section_key": section_key, "new_status": body.status, "doc_id": str(doc_id)},
        ip_address=request.client.host if request.client else None,
    ))

    await db.commit()
    await db.refresh(section)
    return _section_to_response(section)


# ── Comentarios ───────────────────────────────────────────────────────────────

@router.get(
    "/projects/{project_id}/documents/{doc_id}/comments",
    response_model=list[CommentResponse],
    summary="Listar comentarios del documento",
)
async def list_comments(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    section_key: Optional[str] = None,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)
    await _get_document(doc_id, project_id, db)

    query = select(DocumentComment).where(
        DocumentComment.document_id == doc_id
    ).order_by(DocumentComment.created_at.asc())

    if section_key:
        query = query.where(DocumentComment.section_key == section_key)

    result = await db.execute(query)
    comments = result.scalars().all()
    return [await _comment_to_response(c, db) for c in comments]


@router.post(
    "/projects/{project_id}/documents/{doc_id}/comments",
    response_model=CommentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Añadir comentario",
)
async def add_comment(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    body: AddCommentBody,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Cliente o analista pueden comentar.
    El otro rol recibe un email de notificación.
    """
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)
    doc = await _get_document(doc_id, project_id, db)

    # Validar parent_id si se proporciona
    if body.parent_id:
        parent_result = await db.execute(
            select(DocumentComment).where(
                DocumentComment.id == body.parent_id,
                DocumentComment.document_id == doc_id,
            )
        )
        if parent_result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="Comentario padre no encontrado")

    comment = DocumentComment(
        document_id=doc_id,
        section_key=body.section_key,
        author_id=current_user.id,
        content=body.content,
        parent_id=body.parent_id,
    )
    db.add(comment)

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.comment_added",
        resource_type="document_comment",
        resource_id=None,
        metadata_={"doc_id": str(doc_id), "section_key": body.section_key},
        ip_address=request.client.host if request.client else None,
    ))

    await db.flush()  # para tener el id del comentario

    # Email al otro rol:
    # si cliente comenta → email al analista; si analista comenta → email al cliente
    recipient = None
    if _is_client(project, current_user) and project.owner:
        recipient = project.owner
    elif _is_owner(project, current_user) and project.client:
        recipient = project.client

    await db.commit()
    await db.refresh(comment)

    if recipient:
        result = await db.execute(select(Project).where(Project.id == project_id))
        p = result.scalar_one_or_none()
        project_name = p.name if p else str(project_id)
        await email_service.send(
            to=recipient.email,
            template="comment_added",
            context={
                "name": recipient.name,
                "commenter_name": current_user.name,
                "project_name": project_name,
                "section_key": body.section_key,
            },
            db=db,
        )

    return await _comment_to_response(comment, db)


@router.patch(
    "/projects/{project_id}/documents/{doc_id}/comments/{comment_id}",
    response_model=CommentResponse,
    summary="Editar comentario",
)
async def edit_comment(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    comment_id: uuid.UUID,
    body: EditCommentBody,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Solo el autor puede editar su comentario, y solo si no está resuelto."""
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)
    await _get_document(doc_id, project_id, db)

    result = await db.execute(
        select(DocumentComment).where(
            DocumentComment.id == comment_id,
            DocumentComment.document_id == doc_id,
        )
    )
    comment = result.scalar_one_or_none()
    if comment is None:
        raise HTTPException(status_code=404, detail="Comentario no encontrado")

    if comment.author_id != current_user.id:
        raise HTTPException(status_code=403, detail="Solo el autor puede editar este comentario")

    if comment.is_resolved:
        raise HTTPException(status_code=400, detail="No se puede editar un comentario resuelto")

    comment.content = body.content
    await db.commit()
    await db.refresh(comment)
    return await _comment_to_response(comment, db)


@router.post(
    "/projects/{project_id}/documents/{doc_id}/comments/{comment_id}/resolve",
    response_model=CommentResponse,
    summary="Resolver comentario",
)
async def resolve_comment(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    comment_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Solo el owner del proyecto puede resolver comentarios."""
    project = await _get_project(project_id, db)
    _check_project_access(project, current_user)

    if not _is_owner(project, current_user) and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el analista puede resolver comentarios")

    await _get_document(doc_id, project_id, db)

    result = await db.execute(
        select(DocumentComment).where(
            DocumentComment.id == comment_id,
            DocumentComment.document_id == doc_id,
        )
    )
    comment = result.scalar_one_or_none()
    if comment is None:
        raise HTTPException(status_code=404, detail="Comentario no encontrado")

    if comment.is_resolved:
        raise HTTPException(status_code=400, detail="El comentario ya está resuelto")

    comment.is_resolved = True
    comment.resolved_by_id = current_user.id
    comment.resolved_at = datetime.now(timezone.utc)

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.comment_resolved",
        resource_type="document_comment",
        resource_id=comment_id,
        metadata_={"doc_id": str(doc_id)},
        ip_address=request.client.host if request.client else None,
    ))

    await db.commit()
    await db.refresh(comment)
    return await _comment_to_response(comment, db)
