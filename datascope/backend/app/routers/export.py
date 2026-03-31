"""
Exportación completa del proyecto en formato ZIP.
GET /projects/{id}/export
Gate: pdf_export (Plan Pro+).
Incluye: PDF, linaje JSON/MD, glosario MD, imágenes, metadatos.
"""
import io
import json
import uuid
import zipfile
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_pdf_export
from app.core.security import get_current_user
from app.models.audit import AuditLog
from app.models.document import DocumentStatus, RequirementDocument
from app.models.lineage import DataTable, GlossaryTerm, KpiDefinition, TableDependency
from app.models.project import Project
from app.models.user import User
from app.services.storage_service import storage_service

router = APIRouter(tags=["export"])


async def _load_user_with_plan(user_id: uuid.UUID, db: AsyncSession) -> User:
    result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == user_id)
    )
    return result.scalar_one()


@router.get("/projects/{project_id}/export")
async def export_project(
    project_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """
    Genera un ZIP con todos los artefactos del proyecto:
    - document_v{n}.pdf (última versión aprobada)
    - lineage/tables.json, kpis.json, dependencies.json, README.md
    - glossary.md
    - project_summary.json
    Gate: pdf_export.
    """
    user_with_plan = await _load_user_with_plan(current_user.id, db)
    await gate_pdf_export(user_with_plan, db)

    # Cargar proyecto
    project_result = await db.execute(
        select(Project).where(Project.id == project_id, Project.deleted_at.is_(None))
    )
    project = project_result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")
    if project.owner_id != current_user.id and project.client_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Sin acceso")

    # Buscar documento aprobado más reciente
    doc_result = await db.execute(
        select(RequirementDocument)
        .where(
            RequirementDocument.project_id == project_id,
            RequirementDocument.status == DocumentStatus.approved,
        )
        .order_by(RequirementDocument.version.desc())
        .limit(1)
    )
    doc = doc_result.scalar_one_or_none()

    # Cargar linaje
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

    # Cargar glosario
    glossary_result = await db.execute(
        select(GlossaryTerm).where(GlossaryTerm.project_id == project_id).order_by(GlossaryTerm.term)
    )
    glossary_terms = glossary_result.scalars().all()

    # Construir ZIP en memoria
    zip_buffer = io.BytesIO()

    with zipfile.ZipFile(zip_buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:

        # 1. PDF del documento aprobado
        if doc and doc.generated_doc_url:
            try:
                pdf_bytes = await storage_service.download_file(doc.generated_doc_url, "pdfs")
                zf.writestr(f"document_v{doc.version}.pdf", pdf_bytes)
            except Exception:
                pass  # Si falla la descarga del PDF, continuar con el resto

        # 2. Linaje
        if tables:
            tables_data = [
                {
                    "id": str(t.id),
                    "name": t.name,
                    "source_system": t.source_system,
                    "owner": t.owner,
                    "update_frequency": t.update_frequency,
                    "description": t.description,
                    "columns": t.columns_json,
                }
                for t in tables
            ]
            zf.writestr("lineage/tables.json", json.dumps(tables_data, ensure_ascii=False, indent=2))

        if kpis:
            kpis_data = [
                {
                    "id": str(k.id),
                    "name": k.name,
                    "category": k.category,
                    "formula": k.formula,
                    "sql": k.sql,
                    "unit": k.unit,
                    "description": k.description,
                    "source_table_ids": k.source_table_ids,
                }
                for k in kpis
            ]
            zf.writestr("lineage/kpis.json", json.dumps(kpis_data, ensure_ascii=False, indent=2))

        if deps:
            deps_data = [
                {
                    "source_table_id": str(d.source_table_id),
                    "target_table_id": str(d.target_table_id),
                    "join_type": d.join_type,
                    "join_condition": d.join_condition,
                }
                for d in deps
            ]
            zf.writestr("lineage/dependencies.json", json.dumps(deps_data, ensure_ascii=False, indent=2))

        # README de linaje en Markdown
        if tables or kpis or deps:
            readme_lines = [f"# Linaje de Datos — {project.name}\n"]
            if tables:
                readme_lines.append("## Tablas\n")
                for t in tables:
                    readme_lines.append(f"### {t.name}")
                    if t.source_system:
                        readme_lines.append(f"- **Sistema:** {t.source_system}")
                    if t.owner:
                        readme_lines.append(f"- **Propietario:** {t.owner}")
                    if t.columns_json:
                        readme_lines.append("\n| Columna | Tipo |")
                        readme_lines.append("|---------|------|")
                        for col in t.columns_json:
                            readme_lines.append(f"| {col.get('name','')} | {col.get('type','')} |")
                    readme_lines.append("")

            if kpis:
                readme_lines.append("## KPIs\n")
                for k in kpis:
                    readme_lines.append(f"### {k.name}")
                    if k.formula:
                        readme_lines.append(f"- **Fórmula:** `{k.formula}`")
                    if k.unit:
                        readme_lines.append(f"- **Unidad:** {k.unit}")
                    readme_lines.append("")

            if deps:
                readme_lines.append("## Dependencias\n")
                table_name_map = {str(t.id): t.name for t in tables}
                for d in deps:
                    src = table_name_map.get(str(d.source_table_id), str(d.source_table_id))
                    tgt = table_name_map.get(str(d.target_table_id), str(d.target_table_id))
                    readme_lines.append(f"- `{src}` **{d.join_type}** `{tgt}`")
                    if d.join_condition:
                        readme_lines.append(f"  - ON: `{d.join_condition}`")

            zf.writestr("lineage/README.md", "\n".join(readme_lines))

        # 3. Glosario en Markdown
        if glossary_terms:
            glos_lines = [f"# Glosario — {project.name}\n", "| Término | Definición | Sinónimos |", "|---------|-----------|-----------|"]
            for t in glossary_terms:
                synonyms = ", ".join(t.synonyms) if t.synonyms else "—"
                glos_lines.append(f"| {t.term} | {t.definition} | {synonyms} |")
            zf.writestr("glossary.md", "\n".join(glos_lines))

        # 4. Metadatos del proyecto
        summary = {
            "name": project.name,
            "type": project.type,
            "status": project.status,
            "created_at": project.created_at.isoformat(),
            "document_version": doc.version if doc else None,
            "approved_by": doc.approved_by_email if doc else None,
            "approved_at": doc.approved_at.isoformat() if doc and doc.approved_at else None,
            "exported_by": current_user.email,
        }
        zf.writestr("project_summary.json", json.dumps(summary, ensure_ascii=False, indent=2))

    zip_buffer.seek(0)

    db.add(AuditLog(
        user_id=current_user.id,
        action="project.exported",
        resource_type="project",
        resource_id=project_id,
        metadata_={"project_name": project.name},
    ))
    await db.commit()

    filename = f"{project.name.lower().replace(' ', '_')}_export.zip"
    return StreamingResponse(
        zip_buffer,
        media_type="application/zip",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
