"""
Módulo de glosario del proyecto.
Gate: glossary_module (Pro+).
Los términos se inyectan en el prompt de Claude al generar/regenerar documentos.
"""
import uuid
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_glossary_module
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.lineage import GlossaryTerm
from app.models.project import Project
from app.models.user import User

router = APIRouter(tags=["glossary"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class GlossaryTermCreate(BaseModel):
    term: str
    definition: str
    synonyms: list[str] = []
    related_tables: list[str] = []

    @field_validator("term", "definition")
    @classmethod
    def not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("field cannot be empty")
        return v.strip()


class GlossaryTermUpdate(BaseModel):
    term: Optional[str] = None
    definition: Optional[str] = None
    synonyms: Optional[list[str]] = None
    related_tables: Optional[list[str]] = None


class GlossaryTermResponse(BaseModel):
    id: str
    project_id: str
    term: str
    definition: str
    synonyms: list[str]
    related_tables: list[str]
    created_at: str

    model_config = {"from_attributes": True}


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_project_access(project_id: uuid.UUID, user: User, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if (
        project.owner_id != user.id
        and project.client_id != user.id
        and user.role != "superadmin"
    ):
        raise HTTPException(status_code=403, detail="Sin acceso")
    return project


def _to_response(t: GlossaryTerm) -> GlossaryTermResponse:
    return GlossaryTermResponse(
        id=str(t.id),
        project_id=str(t.project_id),
        term=t.term,
        definition=t.definition,
        synonyms=t.synonyms or [],
        related_tables=t.related_tables or [],
        created_at=t.created_at.isoformat(),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("/projects/{project_id}/glossary", response_model=list[GlossaryTermResponse])
async def list_terms(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_glossary_module(user_with_plan, db)
    await _get_project_access(project_id, current_user, db)

    result = await db.execute(
        select(GlossaryTerm)
        .where(GlossaryTerm.project_id == project_id)
        .order_by(GlossaryTerm.term)
    )
    return [_to_response(t) for t in result.scalars().all()]


@router.post(
    "/projects/{project_id}/glossary",
    response_model=GlossaryTermResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_term(
    project_id: uuid.UUID,
    body: GlossaryTermCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_glossary_module(user_with_plan, db)
    await _get_project_access(project_id, current_user, db)

    term = GlossaryTerm(
        project_id=project_id,
        term=body.term,
        definition=body.definition,
        synonyms=body.synonyms,
        related_tables=body.related_tables,
    )
    db.add(term)
    db.add(AuditLog(
        user_id=current_user.id,
        action="glossary.term_added",
        resource_type="glossary_term",
        resource_id=None,
        metadata_={"term": body.term, "project_id": str(project_id)},
    ))
    await db.commit()
    await db.refresh(term)
    return _to_response(term)


@router.patch(
    "/projects/{project_id}/glossary/{term_id}",
    response_model=GlossaryTermResponse,
)
async def update_term(
    project_id: uuid.UUID,
    term_id: uuid.UUID,
    body: GlossaryTermUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_glossary_module(user_with_plan, db)
    await _get_project_access(project_id, current_user, db)

    result = await db.execute(
        select(GlossaryTerm).where(
            GlossaryTerm.id == term_id,
            GlossaryTerm.project_id == project_id,
        )
    )
    term = result.scalar_one_or_none()
    if term is None:
        raise HTTPException(status_code=404, detail="Término no encontrado")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(term, field, value)

    await db.commit()
    await db.refresh(term)
    return _to_response(term)


@router.delete(
    "/projects/{project_id}/glossary/{term_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_term(
    project_id: uuid.UUID,
    term_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_glossary_module(user_with_plan, db)
    await _get_project_access(project_id, current_user, db)

    result = await db.execute(
        select(GlossaryTerm).where(
            GlossaryTerm.id == term_id,
            GlossaryTerm.project_id == project_id,
        )
    )
    term = result.scalar_one_or_none()
    if term is None:
        raise HTTPException(status_code=404, detail="Término no encontrado")

    await db.delete(term)
    await db.commit()
