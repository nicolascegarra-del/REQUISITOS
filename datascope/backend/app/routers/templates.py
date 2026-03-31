"""
Endpoints de plantillas de proyecto.
- GET /templates                      → globales + propias del usuario
- GET /templates/{id}
- POST /projects/{id}/save-as-template  Gate: templates_access
- GET/POST/PATCH/DELETE /admin/templates → solo superadmin
"""
import uuid
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import or_, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_templates_access
from app.core.security import get_current_user, require_role
from app.models.project import Project, ProjectTemplate
from app.models.user import User

router = APIRouter(tags=["templates"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class TemplateResponse(BaseModel):
    id: str
    name: str
    description: str
    project_type: str
    is_global: bool
    created_by: Optional[str]
    wizard_answers_json: dict[str, Any]
    created_at: str

    model_config = {"from_attributes": True}


class SaveAsTemplateBody(BaseModel):
    name: str
    description: str = ""
    is_global: bool = False

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be empty")
        return v.strip()


class TemplateCreate(BaseModel):
    name: str
    description: str = ""
    project_type: str
    is_global: bool = True
    wizard_answers_json: dict[str, Any] = {}

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be empty")
        return v.strip()


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_global: Optional[bool] = None
    wizard_answers_json: Optional[dict[str, Any]] = None


def _to_response(t: ProjectTemplate) -> TemplateResponse:
    return TemplateResponse(
        id=str(t.id),
        name=t.name,
        description=t.description,
        project_type=t.project_type,
        is_global=t.is_global,
        created_by=str(t.created_by) if t.created_by else None,
        wizard_answers_json=t.wizard_answers_json or {},
        created_at=t.created_at.isoformat(),
    )


# ── Endpoints públicos (con JWT) ───────────────────────────────────────────────

@router.get("/templates", response_model=list[TemplateResponse])
async def list_templates(
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Devuelve plantillas globales + las propias del usuario."""
    result = await db.execute(
        select(ProjectTemplate).where(
            or_(
                ProjectTemplate.is_global == True,  # noqa: E712
                ProjectTemplate.created_by == current_user.id,
            )
        ).order_by(ProjectTemplate.is_global.desc(), ProjectTemplate.name)
    )
    return [_to_response(t) for t in result.scalars().all()]


@router.get("/templates/{template_id}", response_model=TemplateResponse)
async def get_template(
    template_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectTemplate).where(ProjectTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if template is None:
        raise HTTPException(status_code=404, detail="Plantilla no encontrada")

    # Solo puede ver si es global, es la suya o es superadmin
    if (
        not template.is_global
        and template.created_by != current_user.id
        and current_user.role != "superadmin"
    ):
        raise HTTPException(status_code=403, detail="Sin acceso a esta plantilla")

    return _to_response(template)


@router.post(
    "/projects/{project_id}/save-as-template",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def save_as_template(
    project_id: uuid.UUID,
    body: SaveAsTemplateBody,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Guarda las respuestas del wizard del proyecto como plantilla reutilizable.
    Gate: templates_access (Pro+).
    Solo el owner puede guardar su proyecto como plantilla.
    """
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_templates_access(user_with_plan, db)

    project_result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el owner puede guardar esta plantilla")

    # Obtener respuestas del documento actual
    from app.models.document import RequirementDocument
    doc_result = await db.execute(
        select(RequirementDocument).where(
            RequirementDocument.project_id == project_id,
            RequirementDocument.is_current == True,
        )
    )
    doc = doc_result.scalar_one_or_none()
    answers = doc.answers_json if doc else {}

    template = ProjectTemplate(
        name=body.name,
        description=body.description,
        project_type=project.type,
        is_global=body.is_global if current_user.role == "superadmin" else False,
        created_by=current_user.id,
        wizard_answers_json=answers,
    )
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return _to_response(template)


# ── Admin endpoints ────────────────────────────────────────────────────────────

@router.get("/admin/templates", response_model=list[TemplateResponse])
async def admin_list_templates(
    current_user: Annotated[User, Depends(require_role("superadmin"))],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectTemplate).order_by(ProjectTemplate.is_global.desc(), ProjectTemplate.name)
    )
    return [_to_response(t) for t in result.scalars().all()]


@router.post(
    "/admin/templates",
    response_model=TemplateResponse,
    status_code=status.HTTP_201_CREATED,
)
async def admin_create_template(
    body: TemplateCreate,
    current_user: Annotated[User, Depends(require_role("superadmin"))],
    db: AsyncSession = Depends(get_db),
):
    template = ProjectTemplate(
        name=body.name,
        description=body.description,
        project_type=body.project_type,
        is_global=body.is_global,
        created_by=current_user.id,
        wizard_answers_json=body.wizard_answers_json,
    )
    db.add(template)
    await db.commit()
    await db.refresh(template)
    return _to_response(template)


@router.patch("/admin/templates/{template_id}", response_model=TemplateResponse)
async def admin_update_template(
    template_id: uuid.UUID,
    body: TemplateUpdate,
    current_user: Annotated[User, Depends(require_role("superadmin"))],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectTemplate).where(ProjectTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if template is None:
        raise HTTPException(status_code=404, detail="Plantilla no encontrada")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(template, field, value)

    await db.commit()
    await db.refresh(template)
    return _to_response(template)


@router.delete(
    "/admin/templates/{template_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def admin_delete_template(
    template_id: uuid.UUID,
    current_user: Annotated[User, Depends(require_role("superadmin"))],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectTemplate).where(ProjectTemplate.id == template_id)
    )
    template = result.scalar_one_or_none()
    if template is None:
        raise HTTPException(status_code=404, detail="Plantilla no encontrada")

    await db.delete(template)
    await db.commit()
