"""
Endpoints de Wizard, Documentos e Imágenes.
"""
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_ai_generations, increment_usage
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.document import (
    DocumentStatus, RequirementDocument, ReferenceImage, WizardStep,
)
from app.models.project import Project, ProjectStatus
from app.models.user import User
from app.services.storage_service import storage_service

router = APIRouter(tags=["wizard & documents"])

# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_project_or_404(
    project_id: uuid.UUID,
    user: User,
    db: AsyncSession,
    require_owner: bool = False,
) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")

    has_access = (
        project.owner_id == user.id
        or project.client_id == user.id
        or user.role == "superadmin"
    )
    if not has_access:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sin acceso")

    if require_owner and project.owner_id != user.id and user.role != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede realizar esta acción")

    return project


# ── Wizard ───────────────────────────────────────────────────────────────────

class WizardStepResponse(BaseModel):
    step_order: int
    title: str
    description: str
    questions_json: list[dict[str, Any]]


@router.get("/projects/{project_id}/wizard", response_model=list[WizardStepResponse])
async def get_wizard_steps(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Devuelve los pasos del wizard filtrados por tipo de proyecto."""
    project = await _get_project_or_404(project_id, current_user, db)

    result = await db.execute(
        select(WizardStep)
        .where(WizardStep.project_type == project.type)
        .order_by(WizardStep.step_order)
    )
    steps = result.scalars().all()

    if not steps:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No hay pasos de wizard definidos para el tipo '{project.type}'",
        )
    return steps


class WizardSubmitRequest(BaseModel):
    answers: dict[str, Any]


class WizardSubmitResponse(BaseModel):
    task_id: str
    document_id: str
    message: str


@router.post("/projects/{project_id}/wizard/submit", response_model=WizardSubmitResponse)
async def submit_wizard(
    project_id: uuid.UUID,
    body: WizardSubmitRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Guarda las respuestas del wizard y encola la generación del documento con Claude.
    Gate: ai_generations_per_month
    """
    from sqlalchemy.orm import selectinload

    # Cargar usuario con plan para el gate
    result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = result.scalar_one()

    project = await _get_project_or_404(project_id, current_user, db)

    # Verificar gate de generaciones IA
    await gate_ai_generations(user_with_plan, db)

    # Calcular nueva versión
    existing_result = await db.execute(
        select(RequirementDocument)
        .where(RequirementDocument.project_id == project_id)
        .order_by(RequirementDocument.version.desc())
        .limit(1)
    )
    last_doc = existing_result.scalar_one_or_none()
    new_version = (last_doc.version + 1) if last_doc else 1

    # Marcar versión anterior como no actual
    if last_doc and last_doc.is_current:
        last_doc.is_current = False

    # Crear nuevo documento en estado draft
    document = RequirementDocument(
        project_id=project_id,
        version=new_version,
        answers_json=body.answers,
        status=DocumentStatus.draft,
        is_current=True,
        created_by_id=current_user.id,
    )
    db.add(document)
    await db.flush()

    # Actualizar estado del proyecto
    project.status = ProjectStatus.in_progress

    # Encolar tarea Celery
    from app.tasks.generate_document import generate_requirements_doc
    task = generate_requirements_doc.delay(str(project_id), str(document.id))

    db.add(AuditLog(
        user_id=current_user.id,
        action="document.version_created",
        resource_type="document",
        resource_id=document.id,
        metadata_={"project_id": str(project_id), "version": new_version},
    ))

    return WizardSubmitResponse(
        task_id=task.id,
        document_id=str(document.id),
        message="Documento en generación. Recibirás una notificación cuando esté listo.",
    )


# ── Imágenes ─────────────────────────────────────────────────────────────────

class ImageResponse(BaseModel):
    id: str
    filename: str
    url: str
    caption: str | None = None
    created_at: str


@router.get("/projects/{project_id}/images", response_model=list[ImageResponse])
async def list_images(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    await _get_project_or_404(project_id, current_user, db)

    result = await db.execute(
        select(ReferenceImage)
        .where(ReferenceImage.project_id == project_id)
        .order_by(ReferenceImage.created_at.asc())
    )
    images = result.scalars().all()

    response = []
    for img in images:
        url = await storage_service.get_signed_url(img.storage_key, "images", expires_seconds=3600)
        response.append(ImageResponse(
            id=str(img.id),
            filename=img.filename,
            url=url,
            caption=img.caption,
            created_at=img.created_at.isoformat(),
        ))
    return response


@router.post("/projects/{project_id}/images", response_model=ImageResponse, status_code=status.HTTP_201_CREATED)
async def upload_image(
    project_id: uuid.UUID,
    file: UploadFile = File(...),
    caption: str | None = Form(default=None),
    current_user: Annotated[User, Depends(get_current_user)] = None,
    db: AsyncSession = Depends(get_db),
):
    await _get_project_or_404(project_id, current_user, db)

    # Validar tipo de archivo
    allowed_types = {"image/jpeg", "image/png", "image/webp"}
    if file.content_type not in allowed_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tipo de archivo no permitido: {file.content_type}. Usa PNG, JPEG o WebP.",
        )

    # Límite de tamaño: 10 MB
    MAX_SIZE = 10 * 1024 * 1024
    file_data = await file.read()
    if len(file_data) > MAX_SIZE:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="La imagen no puede superar 10 MB")

    image_id = uuid.uuid4()
    storage_key = await storage_service.upload_image(
        project_id=project_id,
        image_id=image_id,
        file_data=file_data,
        filename=file.filename or f"{image_id}.jpg",
        content_type=file.content_type or "image/jpeg",
    )

    image = ReferenceImage(
        id=image_id,
        project_id=project_id,
        uploaded_by_id=current_user.id,
        filename=file.filename or f"{image_id}.jpg",
        storage_key=storage_key,
        caption=caption,
    )
    db.add(image)
    await db.flush()

    db.add(AuditLog(
        user_id=current_user.id,
        action="image.uploaded",
        resource_type="image",
        resource_id=image_id,
        metadata_={"project_id": str(project_id), "filename": image.filename},
    ))

    url = await storage_service.get_signed_url(storage_key, "images", expires_seconds=3600)
    return ImageResponse(
        id=str(image.id),
        filename=image.filename,
        url=url,
        caption=image.caption,
        created_at=image.created_at.isoformat(),
    )


@router.delete("/projects/{project_id}/images/{image_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_image(
    project_id: uuid.UUID,
    image_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    project = await _get_project_or_404(project_id, current_user, db)

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede eliminar imágenes")

    result = await db.execute(
        select(ReferenceImage).where(
            ReferenceImage.id == image_id,
            ReferenceImage.project_id == project_id,
        )
    )
    image = result.scalar_one_or_none()
    if image is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Imagen no encontrada")

    await storage_service.delete_file(image.storage_key, "images")
    await db.delete(image)
