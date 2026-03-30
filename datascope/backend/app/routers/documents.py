"""
Endpoints de documentos: historial de versiones, documento actual, descarga PDF,
aprobación y rechazo.
"""
import uuid
from datetime import datetime, timezone
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_ai_generations, gate_pdf_export
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.document import DocumentSection, DocumentStatus, RequirementDocument, SectionStatus
from app.models.project import Project, ProjectStatus
from app.models.user import User
from app.services.email_service import EmailService
from app.services.storage_service import storage_service

email_service = EmailService()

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


class RejectBody(BaseModel):
    reason: str

    @field_validator("reason")
    @classmethod
    def reason_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("reason cannot be empty")
        return v.strip()


@router.post("/projects/{project_id}/documents/{doc_id}/approve", status_code=status.HTTP_200_OK)
async def approve_document(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Solo el cliente asignado al proyecto puede aprobar.
    Requiere que ninguna sección tenga status 'needs_revision'.
    Guarda firma digital: email + IP + timestamp.
    """
    project = await _get_project_access(project_id, current_user, db)

    # Solo el cliente puede aprobar
    if project.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Solo el cliente puede aprobar el documento")

    # Cargar documento con secciones
    doc_result = await db.execute(
        select(RequirementDocument)
        .options(selectinload(RequirementDocument.sections))
        .where(
            RequirementDocument.id == doc_id,
            RequirementDocument.project_id == project_id,
        )
    )
    doc = doc_result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    if doc.status != DocumentStatus.draft and doc.status != DocumentStatus.pending_review:
        raise HTTPException(status_code=400, detail="Solo se puede aprobar un documento en revisión")

    # Verificar que no hay secciones con needs_revision
    blocked = [s.section_key for s in doc.sections if s.status == SectionStatus.needs_revision]
    if blocked:
        raise HTTPException(
            status_code=400,
            detail=f"Las siguientes secciones necesitan revisión: {', '.join(blocked)}",
        )

    # Firma digital
    client_ip = request.client.host if request.client else None
    now = datetime.now(timezone.utc)

    doc.status = DocumentStatus.approved
    doc.approved_at = now
    doc.approved_by_id = current_user.id
    doc.approved_by_email = current_user.email
    doc.approved_ip = client_ip

    # Actualizar estado del proyecto
    project.status = ProjectStatus.approved

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.approved",
        resource_type="requirement_document",
        resource_id=doc_id,
        metadata_={
            "version": doc.version,
            "approved_by_email": current_user.email,
            "approved_ip": client_ip,
        },
        ip_address=client_ip,
    ))

    await db.commit()

    # Email al analista (owner)
    owner_result = await db.execute(select(User).where(User.id == project.owner_id))
    owner = owner_result.scalar_one_or_none()
    if owner:
        await email_service.send(
            to=owner.email,
            template="doc_approved",
            context={"name": owner.name, "version": doc.version, "project_name": project.name},
            db=db,
        )

    return {"message": "Documento aprobado", "approved_at": now.isoformat()}


@router.post("/projects/{project_id}/documents/{doc_id}/reject", status_code=status.HTTP_200_OK)
async def reject_document(
    project_id: uuid.UUID,
    doc_id: uuid.UUID,
    body: RejectBody,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Solo el cliente puede rechazar el documento."""
    project = await _get_project_access(project_id, current_user, db)

    if project.client_id != current_user.id:
        raise HTTPException(status_code=403, detail="Solo el cliente puede rechazar el documento")

    doc_result = await db.execute(
        select(RequirementDocument).where(
            RequirementDocument.id == doc_id,
            RequirementDocument.project_id == project_id,
        )
    )
    doc = doc_result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Documento no encontrado")

    if doc.status == DocumentStatus.approved:
        raise HTTPException(status_code=400, detail="No se puede rechazar un documento ya aprobado")

    doc.status = DocumentStatus.rejected
    client_ip = request.client.host if request.client else None

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.rejected",
        resource_type="requirement_document",
        resource_id=doc_id,
        metadata_={"version": doc.version, "reason": body.reason},
        ip_address=client_ip,
    ))

    await db.commit()

    # Email al analista
    owner_result = await db.execute(select(User).where(User.id == project.owner_id))
    owner = owner_result.scalar_one_or_none()
    if owner:
        await email_service.send(
            to=owner.email,
            template="doc_rejected",
            context={"name": owner.name, "project_name": project.name, "reason": body.reason},
            db=db,
        )

    return {"message": "Documento rechazado"}


class RegenerateBody(BaseModel):
    change_summary: str
    updated_answers: Optional[dict[str, Any]] = None

    @field_validator("change_summary")
    @classmethod
    def summary_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("change_summary cannot be empty")
        return v.strip()


@router.post(
    "/projects/{project_id}/documents/regenerate",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Regenerar documento (nueva versión)",
)
async def regenerate_document(
    project_id: uuid.UUID,
    body: RegenerateBody,
    request: Request,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Solo el owner del proyecto (analista) puede regenerar.
    Crea una nueva versión inmutable y encola la tarea Celery con el contexto
    de comentarios no resueltos del documento anterior.
    Gate: ai_generations_per_month.
    """
    project = await _get_project_access(project_id, current_user, db)

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el analista puede regenerar el documento")

    # Gate: límite de generaciones IA
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_ai_generations(user_with_plan, db)

    # Obtener documento actual
    current_doc_result = await db.execute(
        select(RequirementDocument)
        .options(selectinload(RequirementDocument.sections), selectinload(RequirementDocument.comments))
        .where(
            RequirementDocument.project_id == project_id,
            RequirementDocument.is_current == True,
        )
    )
    current_doc = current_doc_result.scalar_one_or_none()
    if current_doc is None:
        raise HTTPException(status_code=404, detail="No hay documento actual para este proyecto")

    # Recopilar comentarios no resueltos como change_request
    unresolved = [
        f"[{c.section_key}] {c.content}"
        for c in current_doc.comments
        if not c.is_resolved
    ]
    change_request = "\n".join(unresolved) if unresolved else None

    # Resumen de la versión anterior (usar el JSON generado como referencia)
    previous_summary = None
    if current_doc.generated_doc_json:
        summary = current_doc.generated_doc_json.get("executive_summary", "")
        previous_summary = f"Versión {current_doc.version} — Resumen: {summary[:500]}"

    # Marcar doc actual como no current
    current_doc.is_current = False

    # Crear nuevo documento
    new_doc = RequirementDocument(
        project_id=project_id,
        version=current_doc.version + 1,
        answers_json=body.updated_answers if body.updated_answers is not None else current_doc.answers_json,
        status=DocumentStatus.draft,
        is_current=True,
        change_summary=body.change_summary,
        created_by_id=current_user.id,
    )
    db.add(new_doc)
    await db.flush()

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.version_created",
        resource_type="requirement_document",
        resource_id=new_doc.id,
        metadata_={
            "version": new_doc.version,
            "change_summary": body.change_summary,
            "previous_doc_id": str(current_doc.id),
        },
        ip_address=request.client.host if request.client else None,
    ))

    await db.commit()

    # Encolar tarea Celery
    from app.tasks.generate_document import generate_requirements_doc
    generate_requirements_doc.delay(
        str(project_id),
        str(new_doc.id),
        previous_version_summary=previous_summary,
        change_request=change_request,
    )

    # Email al cliente si está asignado
    if project.client_id:
        client_result = await db.execute(select(User).where(User.id == project.client_id))
        client = client_result.scalar_one_or_none()
        if client:
            await email_service.send(
                to=client.email,
                template="doc_ready",
                context={
                    "name": client.name,
                    "version": new_doc.version,
                    "project_name": project.name,
                },
                db=db,
            )

    return {
        "document_id": str(new_doc.id),
        "version": new_doc.version,
        "message": f"Generando versión {new_doc.version}. Recibirás una notificación cuando esté lista.",
    }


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
