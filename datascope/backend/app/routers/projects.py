"""
CRUD de proyectos con feature gates para límites por plan.
"""
import uuid
from typing import Annotated, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.feature_gates import gate_max_projects, increment_usage
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.project import Project, ProjectStatus, ProjectTemplate
from app.models.user import User
from app.schemas.projects import ProjectCreate, ProjectResponse, ProjectUpdate

router = APIRouter(prefix="/projects", tags=["projects"])


@router.get("", response_model=list[ProjectResponse])
async def list_projects(
    archived: Optional[Literal["true", "false", "all"]] = "false",
    current_user: Annotated[User, Depends(get_current_user)] = None,  # type: ignore[assignment]
    db: AsyncSession = Depends(get_db),
):
    """
    Lista proyectos donde el usuario es owner o client.
    ?archived=false (default) → solo activos
    ?archived=true → solo archivados
    ?archived=all → todos
    """
    conditions = [
        Project.deleted_at.is_(None),
        (Project.owner_id == current_user.id) | (Project.client_id == current_user.id),
    ]

    if archived == "false":
        conditions.append(Project.status != ProjectStatus.archived)
    elif archived == "true":
        conditions.append(Project.status == ProjectStatus.archived)
    # archived == "all" → sin filtro de status

    result = await db.execute(
        select(Project).where(*conditions).order_by(Project.created_at.desc())
    )
    return result.scalars().all()


@router.post("", response_model=ProjectResponse, status_code=status.HTTP_201_CREATED)
async def create_project(
    body: ProjectCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    # Cargar plan para verificar límites
    from sqlalchemy.orm import selectinload as sl
    result = await db.execute(
        select(User).options(sl(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = result.scalar_one()

    await gate_max_projects(user_with_plan, db)

    # Si se proporciona template, copiar wizard_answers_json
    wizard_answers = {}
    if body.template_id:
        tmpl_result = await db.execute(
            select(ProjectTemplate).where(ProjectTemplate.id == body.template_id)
        )
        template = tmpl_result.scalar_one_or_none()
        if template:
            wizard_answers = template.wizard_answers_json or {}

    project = Project(
        name=body.name,
        type=body.type,
        description=body.description,
        owner_id=current_user.id,
        template_id=body.template_id,
        status=ProjectStatus.draft,
    )
    db.add(project)
    await db.flush()

    await increment_usage(current_user.id, "projects_created", db)

    db.add(AuditLog(
        user_id=current_user.id,
        action="project.created",
        resource_type="project",
        resource_id=project.id,
        metadata_={"name": project.name, "type": project.type},
    ))

    return project


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Project).where(
            Project.id == project_id,
            Project.deleted_at.is_(None),
        )
    )
    project = result.scalar_one_or_none()

    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and project.client_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sin acceso a este proyecto")

    return project


@router.patch("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: uuid.UUID,
    body: ProjectUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()

    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede editar el proyecto")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(project, field, value)

    return project


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()

    if project is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Solo el propietario puede eliminar el proyecto")

    if project.status == ProjectStatus.approved:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No se puede eliminar un proyecto aprobado",
        )

    project.soft_delete()

    db.add(AuditLog(
        user_id=current_user.id,
        action="project.deleted",
        resource_type="project",
        resource_id=project.id,
        metadata_={"name": project.name},
    ))


@router.patch("/{project_id}/archive", response_model=ProjectResponse)
async def archive_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Archiva el proyecto. Solo el owner puede archivar.
    Solo se puede archivar si el estado es 'approved' o 'closed'.
    """
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el propietario puede archivar el proyecto")

    if project.status not in (ProjectStatus.approved, ProjectStatus.closed):
        raise HTTPException(
            status_code=400,
            detail="Solo se pueden archivar proyectos aprobados o cerrados",
        )

    project.status = ProjectStatus.archived

    db.add(AuditLog(
        user_id=current_user.id,
        action="project.archived",
        resource_type="project",
        resource_id=project.id,
        metadata_={"name": project.name},
    ))

    await db.commit()
    await db.refresh(project)
    return project


@router.patch("/{project_id}/unarchive", response_model=ProjectResponse)
async def unarchive_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Desarchiva el proyecto (lo pone en estado 'closed')."""
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el propietario puede desarchivar el proyecto")

    if project.status != ProjectStatus.archived:
        raise HTTPException(status_code=400, detail="El proyecto no está archivado")

    project.status = ProjectStatus.closed

    db.add(AuditLog(
        user_id=current_user.id,
        action="project.unarchived",
        resource_type="project",
        resource_id=project.id,
        metadata_={"name": project.name},
    ))

    await db.commit()
    await db.refresh(project)
    return project
