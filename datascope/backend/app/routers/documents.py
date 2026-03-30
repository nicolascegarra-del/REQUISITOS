"""
Endpoints de documentos: historial de versiones, documento actual y descarga PDF.
"""
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_pdf_export
from app.core.security import get_current_user
from app.models.document import DocumentSection, DocumentStatus, RequirementDocument, SectionStatus
from app.models.project import Project
from app.models.user import User
from app.services.storage_service import storage_service

router = APIRouter(tags=["documents"])


class SectionResponse(BaseModel):
    section_key: str
    status: str


class DocumentResponse(BaseModel):
    id: str
    version: int
    status: str
    generated_doc_json: dict[str, Any] | None = None
    generated_doc_url: str | None = None
    change_summary: str | None = None
    approved_by_email: str | None = None
    approved_at: str | None = None
    created_at: str
    sections: list[SectionResponse] = []

    model_config = {"from_attributes": True}


async def _get_project_access(project_id: uuid.UUID, user: User, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.owner_id != user.id and project.client_id != user.id and user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Sin acceso")
    return project


@router.get("/projects/{project_id}/documents", response_model=list[DocumentResponse])
async def list_documents(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Historial de todas las versiones del documento."""
    await _get_project_access(project_id, current_user, db)

    result = await db.execute(
        select(RequirementDocument)
        .options(selectinload(RequirementDocument.sections))
        .where(RequirementDocument.project_id == project_id)
        .order_by(RequirementDocument.version.desc())
    )
    docs = result.scalars().all()
    return [_doc_to_response(d) for d in docs]


@router.get("/projects/{project_id}/documents/current", response_model=DocumentResponse)
async def get_current_document(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Devuelve la versión activa del documento."""
    await _get_project_access(project_id, current_user, db)

    result = await db.execute(
        select(RequirementDocument)
        .options(selectinload(RequirementDocument.sections))
        .where(
            RequirementDocument.project_id == project_id,
            RequirementDocument.is_current == True,
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="No hay documento generado para este proyecto")
    return _doc_to_response(doc)


@router.get("/projects/{project_id}/documents/{doc_id}/pdf")
async def get_pdf_url(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Genera URL firmada del PDF. Gate: pdf_export."""
    from sqlalchemy.orm import selectinload as sl

    user_result = await db.execute(
        select(User).options(sl(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_pdf_export(user_with_plan, db)

    await _get_project_access(project_id, current_user, db)

    doc_result = await db.execute(
        select(RequirementDocument).where(
            RequirementDocument.id == doc_id,
            RequirementDocument.project_id == project_id,
        )
    )
    doc = doc_result.scalar_one_or_none()
    if doc is None or not doc.generated_doc_url:
        raise HTTPException(status_code=404, detail="PDF no disponible")

    url = await storage_service.get_signed_url(doc.generated_doc_url, "pdfs", expires_seconds=86400)
    return {"url": url}


def _doc_to_response(doc: RequirementDocument) -> DocumentResponse:
    return DocumentResponse(
        id=str(doc.id),
        version=doc.version,
        status=doc.status,
        generated_doc_json=doc.generated_doc_json,
        generated_doc_url=doc.generated_doc_url,
        change_summary=doc.change_summary,
        approved_by_email=doc.approved_by_email,
        approved_at=doc.approved_at.isoformat() if doc.approved_at else None,
        created_at=doc.created_at.isoformat(),
        sections=[SectionResponse(section_key=s.section_key, status=s.status) for s in doc.sections],
    )
