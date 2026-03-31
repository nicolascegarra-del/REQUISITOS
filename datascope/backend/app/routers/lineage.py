"""
Módulo de linaje de datos: tablas, KPIs, dependencias y exportación.
Gate: lineage_module (Pro+). advanced_exports para la exportación.
"""
import json
import uuid
from typing import Annotated, Any, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import Response
from pydantic import BaseModel, field_validator
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_advanced_exports, gate_lineage_module
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.lineage import DataTable, KpiDefinition, TableDependency
from app.models.project import Project
from app.models.user import User

router = APIRouter(tags=["lineage"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class ColumnSchema(BaseModel):
    name: str
    type: str
    description: str = ""


class DataTableCreate(BaseModel):
    name: str
    source_system: Optional[str] = None
    owner: Optional[str] = None
    update_frequency: Optional[str] = None
    description: Optional[str] = None
    columns_json: list[ColumnSchema] = []

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be empty")
        return v.strip()


class DataTableUpdate(BaseModel):
    name: Optional[str] = None
    source_system: Optional[str] = None
    owner: Optional[str] = None
    update_frequency: Optional[str] = None
    description: Optional[str] = None
    columns_json: Optional[list[ColumnSchema]] = None


class DataTableResponse(BaseModel):
    id: str
    project_id: str
    name: str
    source_system: Optional[str]
    owner: Optional[str]
    update_frequency: Optional[str]
    description: Optional[str]
    columns_json: list[dict[str, Any]]
    created_at: str

    model_config = {"from_attributes": True}


class KpiCreate(BaseModel):
    name: str
    category: Optional[str] = None
    formula: Optional[str] = None
    sql: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    source_table_ids: list[str] = []

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("name cannot be empty")
        return v.strip()


class KpiUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    formula: Optional[str] = None
    sql: Optional[str] = None
    unit: Optional[str] = None
    description: Optional[str] = None
    source_table_ids: Optional[list[str]] = None


class KpiResponse(BaseModel):
    id: str
    project_id: str
    name: str
    category: Optional[str]
    formula: Optional[str]
    sql: Optional[str]
    unit: Optional[str]
    description: Optional[str]
    source_table_ids: list[str]
    created_at: str

    model_config = {"from_attributes": True}


class DependencyCreate(BaseModel):
    source_table_id: uuid.UUID
    target_table_id: uuid.UUID
    join_type: str = "INNER JOIN"
    join_condition: Optional[str] = None


class DependencyResponse(BaseModel):
    id: str
    project_id: str
    source_table_id: str
    source_table_name: Optional[str] = None
    target_table_id: str
    target_table_name: Optional[str] = None
    join_type: str
    join_condition: Optional[str]
    created_at: str

    model_config = {"from_attributes": True}


# ── Helpers ──────────────────────────────────────────────────────────────────

async def _get_project_owner(project_id: uuid.UUID, user: User, db: AsyncSession) -> Project:
    result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.owner_id != user.id and user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el analista puede acceder al linaje")
    return project


async def _load_user_with_plan(user_id: uuid.UUID, db: AsyncSession) -> User:
    result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == user_id)
    )
    return result.scalar_one()


def _table_to_response(t: DataTable) -> DataTableResponse:
    return DataTableResponse(
        id=str(t.id),
        project_id=str(t.project_id),
        name=t.name,
        source_system=t.source_system,
        owner=t.owner,
        update_frequency=t.update_frequency,
        description=t.description,
        columns_json=t.columns_json,
        created_at=t.created_at.isoformat(),
    )


def _kpi_to_response(k: KpiDefinition) -> KpiResponse:
    return KpiResponse(
        id=str(k.id),
        project_id=str(k.project_id),
        name=k.name,
        category=k.category,
        formula=k.formula,
        sql=k.sql,
        unit=k.unit,
        description=k.description,
        source_table_ids=k.source_table_ids or [],
        created_at=k.created_at.isoformat(),
    )


async def _dep_to_response(d: TableDependency, db: AsyncSession) -> DependencyResponse:
    src_name = None
    tgt_name = None
    if d.source_table_id:
        res = await db.execute(select(DataTable.name).where(DataTable.id == d.source_table_id))
        src_name = res.scalar_one_or_none()
    if d.target_table_id:
        res = await db.execute(select(DataTable.name).where(DataTable.id == d.target_table_id))
        tgt_name = res.scalar_one_or_none()

    return DependencyResponse(
        id=str(d.id),
        project_id=str(d.project_id),
        source_table_id=str(d.source_table_id),
        source_table_name=src_name,
        target_table_id=str(d.target_table_id),
        target_table_name=tgt_name,
        join_type=d.join_type,
        join_condition=d.join_condition,
        created_at=d.created_at.isoformat(),
    )


# ── Tablas ────────────────────────────────────────────────────────────────────

@router.get("/projects/{project_id}/lineage/tables", response_model=list[DataTableResponse])
async def list_tables(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(DataTable).where(DataTable.project_id == project_id).order_by(DataTable.created_at)
    )
    return [_table_to_response(t) for t in result.scalars().all()]


@router.post(
    "/projects/{project_id}/lineage/tables",
    response_model=DataTableResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_table(
    project_id: uuid.UUID,
    body: DataTableCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    table = DataTable(
        project_id=project_id,
        name=body.name,
        source_system=body.source_system,
        owner=body.owner,
        update_frequency=body.update_frequency,
        description=body.description,
        columns_json=[c.model_dump() for c in body.columns_json],
    )
    db.add(table)
    db.add(AuditLog(
        user_id=current_user.id,
        action="lineage.table_added",
        resource_type="data_table",
        resource_id=None,
        metadata_={"name": body.name, "project_id": str(project_id)},
    ))
    await db.commit()
    await db.refresh(table)
    return _table_to_response(table)


@router.patch("/projects/{project_id}/lineage/tables/{table_id}", response_model=DataTableResponse)
async def update_table(
    project_id: uuid.UUID,
    table_id: uuid.UUID,
    body: DataTableUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(DataTable).where(DataTable.id == table_id, DataTable.project_id == project_id)
    )
    table = result.scalar_one_or_none()
    if table is None:
        raise HTTPException(status_code=404, detail="Tabla no encontrada")

    for field, value in body.model_dump(exclude_unset=True).items():
        if field == "columns_json" and value is not None:
            setattr(table, field, [c.model_dump() if hasattr(c, "model_dump") else c for c in value])
        else:
            setattr(table, field, value)

    await db.commit()
    await db.refresh(table)
    return _table_to_response(table)


@router.delete(
    "/projects/{project_id}/lineage/tables/{table_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_table(
    project_id: uuid.UUID,
    table_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(DataTable).where(DataTable.id == table_id, DataTable.project_id == project_id)
    )
    table = result.scalar_one_or_none()
    if table is None:
        raise HTTPException(status_code=404, detail="Tabla no encontrada")

    await db.delete(table)
    await db.commit()


# ── KPIs ──────────────────────────────────────────────────────────────────────

@router.get("/projects/{project_id}/lineage/kpis", response_model=list[KpiResponse])
async def list_kpis(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(KpiDefinition).where(KpiDefinition.project_id == project_id).order_by(KpiDefinition.created_at)
    )
    return [_kpi_to_response(k) for k in result.scalars().all()]


@router.post(
    "/projects/{project_id}/lineage/kpis",
    response_model=KpiResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_kpi(
    project_id: uuid.UUID,
    body: KpiCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    kpi = KpiDefinition(
        project_id=project_id,
        name=body.name,
        category=body.category,
        formula=body.formula,
        sql=body.sql,
        unit=body.unit,
        description=body.description,
        source_table_ids=body.source_table_ids,
    )
    db.add(kpi)
    db.add(AuditLog(
        user_id=current_user.id,
        action="lineage.kpi_added",
        resource_type="kpi_definition",
        resource_id=None,
        metadata_={"name": body.name, "project_id": str(project_id)},
    ))
    await db.commit()
    await db.refresh(kpi)
    return _kpi_to_response(kpi)


@router.patch("/projects/{project_id}/lineage/kpis/{kpi_id}", response_model=KpiResponse)
async def update_kpi(
    project_id: uuid.UUID,
    kpi_id: uuid.UUID,
    body: KpiUpdate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(KpiDefinition).where(KpiDefinition.id == kpi_id, KpiDefinition.project_id == project_id)
    )
    kpi = result.scalar_one_or_none()
    if kpi is None:
        raise HTTPException(status_code=404, detail="KPI no encontrado")

    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(kpi, field, value)

    await db.commit()
    await db.refresh(kpi)
    return _kpi_to_response(kpi)


@router.delete(
    "/projects/{project_id}/lineage/kpis/{kpi_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_kpi(
    project_id: uuid.UUID,
    kpi_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(KpiDefinition).where(KpiDefinition.id == kpi_id, KpiDefinition.project_id == project_id)
    )
    kpi = result.scalar_one_or_none()
    if kpi is None:
        raise HTTPException(status_code=404, detail="KPI no encontrado")

    await db.delete(kpi)
    await db.commit()


# ── Dependencias ──────────────────────────────────────────────────────────────

@router.get("/projects/{project_id}/lineage/dependencies", response_model=list[DependencyResponse])
async def list_dependencies(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(TableDependency).where(TableDependency.project_id == project_id)
    )
    deps = result.scalars().all()
    return [await _dep_to_response(d, db) for d in deps]


@router.post(
    "/projects/{project_id}/lineage/dependencies",
    response_model=DependencyResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_dependency(
    project_id: uuid.UUID,
    body: DependencyCreate,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    # Verificar que ambas tablas pertenecen al proyecto
    for tid in (body.source_table_id, body.target_table_id):
        res = await db.execute(
            select(DataTable).where(DataTable.id == tid, DataTable.project_id == project_id)
        )
        if res.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail=f"Tabla {tid} no encontrada en el proyecto")

    dep = TableDependency(
        project_id=project_id,
        source_table_id=body.source_table_id,
        target_table_id=body.target_table_id,
        join_type=body.join_type,
        join_condition=body.join_condition,
    )
    db.add(dep)
    db.add(AuditLog(
        user_id=current_user.id,
        action="lineage.dependency_added",
        resource_type="table_dependency",
        resource_id=None,
        metadata_={
            "source": str(body.source_table_id),
            "target": str(body.target_table_id),
            "join_type": body.join_type,
        },
    ))
    await db.commit()
    await db.refresh(dep)
    return await _dep_to_response(dep, db)


@router.delete(
    "/projects/{project_id}/lineage/dependencies/{dep_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_dependency(
    project_id: uuid.UUID,
    dep_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_lineage_module(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    result = await db.execute(
        select(TableDependency).where(
            TableDependency.id == dep_id, TableDependency.project_id == project_id
        )
    )
    dep = result.scalar_one_or_none()
    if dep is None:
        raise HTTPException(status_code=404, detail="Dependencia no encontrada")

    await db.delete(dep)
    await db.commit()


# ── Exportación ───────────────────────────────────────────────────────────────

@router.get("/projects/{project_id}/lineage/export")
async def export_lineage(
    project_id: uuid.UUID,
    format: str = "json",
    current_user: Annotated[User, Depends(get_current_user)] = None,  # type: ignore[assignment]
    db: AsyncSession = Depends(get_db),
):
    """
    Exporta el linaje completo del proyecto en JSON o Markdown.
    Gate: advanced_exports.
    """
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_advanced_exports(user_with_plan, db)
    await _get_project_owner(project_id, current_user, db)

    tables_result = await db.execute(
        select(DataTable).where(DataTable.project_id == project_id)
    )
    tables = tables_result.scalars().all()

    kpis_result = await db.execute(
        select(KpiDefinition).where(KpiDefinition.project_id == project_id)
    )
    kpis = kpis_result.scalars().all()

    deps_result = await db.execute(
        select(TableDependency).where(TableDependency.project_id == project_id)
    )
    deps = deps_result.scalars().all()

    if format == "markdown":
        lines = ["# Linaje de Datos\n"]
        lines.append("## Tablas\n")
        for t in tables:
            lines.append(f"### {t.name}")
            if t.source_system:
                lines.append(f"- **Sistema fuente:** {t.source_system}")
            if t.owner:
                lines.append(f"- **Propietario:** {t.owner}")
            if t.update_frequency:
                lines.append(f"- **Frecuencia:** {t.update_frequency}")
            if t.columns_json:
                lines.append("\n| Columna | Tipo | Descripción |")
                lines.append("|---------|------|-------------|")
                for col in t.columns_json:
                    lines.append(f"| {col.get('name','')} | {col.get('type','')} | {col.get('description','')} |")
            lines.append("")

        lines.append("## KPIs\n")
        for k in kpis:
            lines.append(f"### {k.name}")
            if k.category:
                lines.append(f"- **Categoría:** {k.category}")
            if k.unit:
                lines.append(f"- **Unidad:** {k.unit}")
            if k.formula:
                lines.append(f"- **Fórmula:** `{k.formula}`")
            if k.sql:
                lines.append(f"\n```sql\n{k.sql}\n```")
            lines.append("")

        lines.append("## Dependencias\n")
        for d in deps:
            src = next((t.name for t in tables if t.id == d.source_table_id), str(d.source_table_id))
            tgt = next((t.name for t in tables if t.id == d.target_table_id), str(d.target_table_id))
            lines.append(f"- `{src}` **{d.join_type}** `{tgt}`")
            if d.join_condition:
                lines.append(f"  - ON: `{d.join_condition}`")

        content = "\n".join(lines)
        return Response(
            content=content,
            media_type="text/markdown",
            headers={"Content-Disposition": "attachment; filename=lineage.md"},
        )

    # JSON export
    data = {
        "tables": [_table_to_response(t).model_dump() for t in tables],
        "kpis": [_kpi_to_response(k).model_dump() for k in kpis],
        "dependencies": [
            {
                "source_table_id": str(d.source_table_id),
                "target_table_id": str(d.target_table_id),
                "join_type": d.join_type,
                "join_condition": d.join_condition,
            }
            for d in deps
        ],
    }
    return Response(
        content=json.dumps(data, ensure_ascii=False, indent=2),
        media_type="application/json",
        headers={"Content-Disposition": "attachment; filename=lineage.json"},
    )
