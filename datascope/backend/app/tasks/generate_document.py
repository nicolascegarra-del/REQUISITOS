"""
Celery Task: Generación de documento de requisitos con Claude.
Flujo completo: cargar contexto → Claude → JSON → PDF → MinIO → notificar.
"""
import json
import logging
import uuid
from datetime import timezone

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """
Eres un experto en ingeniería de datos y análisis de requisitos.
Genera un documento técnico estructurado con estas secciones exactas como claves JSON:

{
  "executive_summary": "string con resumen ejecutivo",
  "business_objective": "string con objetivo de negocio",
  "data_sources": ["lista de fuentes de datos con descripción"],
  "data_specification": ["lista de especificaciones técnicas de los datos"],
  "business_rules": ["lista de reglas de negocio"],
  "update_frequency_and_sla": "string describiendo frecuencia y SLA",
  "risks_and_dependencies": ["lista de riesgos y dependencias identificadas"],
  "acceptance_criteria": ["lista de criterios de aceptación medibles"],
  "next_steps": ["lista de próximos pasos recomendados"]
}

Si se incluyen imágenes de referencia visual, analízalas e incorpora observaciones
sobre el estilo visual esperado en la sección 'data_specification'.
Si se incluye glosario, úsalo para usar la terminología exacta del cliente.
Si es una regeneración, incorpora los cambios solicitados en los comentarios.
Responde SOLO con el JSON válido. Sin preamble, sin markdown, sin texto adicional.
""".strip()

REQUIRED_SECTIONS = [
    "executive_summary", "business_objective", "data_sources",
    "data_specification", "business_rules", "update_frequency_and_sla",
    "risks_and_dependencies", "acceptance_criteria", "next_steps",
]


def _build_user_prompt(context: dict) -> list[dict]:
    """Construye el mensaje de usuario para Claude con el contexto completo."""
    text_parts = [
        f"Tipo de proyecto: {context['project_type']}",
        "",
        "=== RESPUESTAS DEL WIZARD ===",
        json.dumps(context["answers"], ensure_ascii=False, indent=2),
    ]

    if context.get("glossary"):
        text_parts += [
            "",
            "=== GLOSARIO DEL PROYECTO ===",
            json.dumps(context["glossary"], ensure_ascii=False, indent=2),
        ]

    if context.get("previous_version_summary"):
        text_parts += [
            "",
            "=== RESUMEN DE VERSIÓN ANTERIOR ===",
            context["previous_version_summary"],
        ]

    if context.get("change_request"):
        text_parts += [
            "",
            "=== CAMBIOS SOLICITADOS POR EL CLIENTE ===",
            context["change_request"],
        ]

    content = [{"type": "text", "text": "\n".join(text_parts)}]

    # Adjuntar imágenes de referencia (URLs firmadas)
    if context.get("reference_images"):
        for img in context["reference_images"]:
            content.append({
                "type": "image",
                "source": {"type": "url", "url": img["url"]},
            })
            if img.get("caption"):
                content.append({
                    "type": "text",
                    "text": f"[Imagen anterior: {img['caption']}]",
                })

    return content


def generate_requirements_doc(
    project_id_str: str,
    document_id_str: str,
    previous_version_summary: str | None = None,
    change_request: str | None = None,
):
    """
    Tarea Celery que genera el documento de requisitos con Claude.
    Para regeneraciones, pasar previous_version_summary y change_request.
    """
    import asyncio
    return asyncio.run(_async_generate(
        project_id_str,
        document_id_str,
        previous_version_summary=previous_version_summary,
        change_request=change_request,
    ))


async def _async_generate(
    project_id_str: str,
    document_id_str: str,
    previous_version_summary: str | None = None,
    change_request: str | None = None,
):
    """Lógica async de la generación (llamada desde la tarea Celery sync)."""
    import anthropic
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    from app.core.config import settings
    from app.core.database import AsyncSessionLocal
    from app.core.feature_gates import increment_usage
    from app.models.audit import AuditLog
    from app.models.document import DocumentSection, DocumentStatus, RequirementDocument, SectionStatus
    from app.models.project import Project
    from app.models.document import ReferenceImage
    from app.services.email_service import email_service
    from app.services.pdf_service import generate_document_pdf
    from app.services.storage_service import storage_service

    project_id = uuid.UUID(project_id_str)
    document_id = uuid.UUID(document_id_str)

    async with AsyncSessionLocal() as db:
        # 1. Cargar proyecto y documento
        doc_result = await db.execute(
            select(RequirementDocument)
            .options(selectinload(RequirementDocument.project))
            .where(RequirementDocument.id == document_id)
        )
        document = doc_result.scalar_one_or_none()
        if document is None:
            logger.error("Documento %s no encontrado", document_id)
            return

        project = document.project

        try:
            # 2. Cargar imágenes del proyecto con URLs firmadas
            img_result = await db.execute(
                select(ReferenceImage).where(ReferenceImage.project_id == project_id)
            )
            images = img_result.scalars().all()

            reference_images = []
            for img in images:
                try:
                    url = await storage_service.get_signed_url(img.storage_key, "images", expires_seconds=3600)
                    reference_images.append({"url": url, "caption": img.caption or ""})
                except Exception:
                    pass  # Si falla la URL firmada, continuar sin esa imagen

            # 3. Cargar glosario del proyecto (Sprint 4)
            from app.models.lineage import GlossaryTerm
            glossary_result = await db.execute(
                select(GlossaryTerm).where(GlossaryTerm.project_id == project_id)
            )
            glossary_terms = glossary_result.scalars().all()
            glossary = [
                {
                    "term": t.term,
                    "definition": t.definition,
                    "synonyms": t.synonyms or [],
                }
                for t in glossary_terms
            ]

            # 4. Construir contexto
            context = {
                "project_type": project.type,
                "answers": document.answers_json,
                "reference_images": reference_images,
                "glossary": glossary,
                "previous_version_summary": previous_version_summary,
                "change_request": change_request,
            }

            # 4. Llamar a Claude
            client = anthropic.Anthropic(api_key=settings.ANTHROPIC_API_KEY)
            user_content = _build_user_prompt(context)

            response = client.messages.create(
                model="claude-sonnet-4-20250514",
                max_tokens=4000,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_content}],
            )

            raw_text = response.content[0].text.strip()

            # 5. Parsear JSON de respuesta
            try:
                doc_json = json.loads(raw_text)
            except json.JSONDecodeError:
                # Intentar extraer JSON si hay texto alrededor
                import re
                match = re.search(r'\{[\s\S]*\}', raw_text)
                if match:
                    doc_json = json.loads(match.group())
                else:
                    raise ValueError(f"Claude no devolvió JSON válido: {raw_text[:200]}")

            # Validar secciones requeridas
            missing = [s for s in REQUIRED_SECTIONS if s not in doc_json]
            if missing:
                logger.warning("Secciones faltantes en respuesta Claude: %s", missing)

            # 6. Guardar documento generado
            document.generated_doc_json = doc_json

            # 7. Crear DocumentSection por cada sección
            for section_key in REQUIRED_SECTIONS:
                if section_key in doc_json:
                    db.add(DocumentSection(
                        document_id=document.id,
                        section_key=section_key,
                        status=SectionStatus.pending,
                    ))

            # 8. Generar PDF con WeasyPrint
            pdf_bytes = generate_document_pdf(
                project_name=project.name,
                version=document.version,
                doc_json=doc_json,
                reference_images=reference_images,
            )

            # 9. Subir PDF a MinIO
            storage_key = await storage_service.upload_pdf(project_id, document.version, pdf_bytes)
            document.generated_doc_url = storage_key

            # 10. Actualizar estado del documento
            document.status = DocumentStatus.pending_review

            # 11. Incrementar contadores de uso
            await increment_usage(document.created_by_id, "ai_generations", db)
            await increment_usage(document.created_by_id, "pdfs_exported", db)

            # 12. AuditLog
            db.add(AuditLog(
                user_id=document.created_by_id,
                action="document.generated",
                resource_type="document",
                resource_id=document.id,
                metadata_={"version": document.version, "project_id": str(project_id)},
            ))

            await db.commit()

            # 13. Enviar email al owner (y al cliente si existe)
            recipients = [project.owner_id]
            if project.client_id:
                recipients.append(project.client_id)

            from app.models.user import User
            for user_id in set(recipients):
                user_result = await db.execute(select(User).where(User.id == user_id))
                recipient = user_result.scalar_one_or_none()
                if recipient:
                    await email_service.send(
                        to=recipient.email,
                        template="doc_ready",
                        context={
                            "name": recipient.name,
                            "project_name": project.name,
                            "version": document.version,
                            "token": "",  # sin token para owner
                        },
                    )

            logger.info(
                "Documento v%d generado para proyecto '%s' (%s)",
                document.version, project.name, project_id,
            )

        except Exception as e:
            logger.error("Error generando documento %s: %s", document_id, e, exc_info=True)
            document.status = DocumentStatus.draft  # Revertir a draft

            db.add(AuditLog(
                user_id=document.created_by_id,
                action="document.generation_failed",
                resource_type="document",
                resource_id=document.id,
                metadata_={"error": str(e)},
            ))

            await db.commit()


# Registrar como tarea Celery
from app.tasks.worker import celery_app  # noqa: E402

generate_requirements_doc = celery_app.task(
    name="generate_requirements_doc",
    bind=False,
)(generate_requirements_doc)
