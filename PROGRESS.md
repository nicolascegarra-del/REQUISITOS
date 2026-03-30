# DataScope — Progreso de Desarrollo

## Sprint actual: 2
## Última tarea completada: 2.8 (Sprint 2 completo)
## Fecha última actualización: 2026-03-30

## Completado

### Sprint 1
- [x] 1.1 — Estructura del monorepo y Docker Compose
- [x] 1.2 — Modelos SQLAlchemy + Alembic
- [x] 1.3 — Seed automático en startup
- [x] 1.4 — Core de seguridad + Auth endpoints
- [x] 1.5 — Feature Gates
- [x] 1.6 — CRUD de Proyectos
- [x] 1.7 — Integración Stripe completa
- [x] 1.8 — EmailConfig + Email Service dinámico
- [x] 1.9 — Frontend: Auth + Dashboard base
- [x] 1.10 — Frontend: Proyectos CRUD
- [x] 1.11 — Frontend: Recuperación de contraseña y verificación email

### Sprint 2
- [x] 2.1 — Modelos de documentos e imágenes + seed WizardSteps (dashboard y pipeline, 6 fases)
- [x] 2.2 — MinIO: Storage Service (upload_image, upload_pdf, get_signed_url, delete_file)
- [x] 2.3 — Endpoints Wizard (GET steps, POST submit) + Imágenes (GET, POST upload, DELETE)
- [x] 2.4 — Celery Task: Generación con Claude (claude-sonnet-4-20250514, JSON + PDF + MinIO)
- [x] 2.5 — PDF con WeasyPrint (header, secciones, galería imágenes, footer aprobación)
- [x] 2.6 — Frontend: Wizard Multistep (6 pasos, barra progreso, image upload drag&drop)
- [x] 2.7 — Frontend: Visor de Documento (secciones, polling generación, descarga PDF)
- [x] 2.8 — Frontend: Onboarding Checklist (widget flotante, localStorage, steps guiados)

## En progreso
(ninguno — Sprint 2 completado)

## Pendiente
- [ ] SPRINT 3 — Revisión, Versiones y Comentarios (ver sprint_plan.md)

## Bloqueantes
- ⚠️ Migración Alembic pendiente: `docker-compose exec backend alembic revision --autogenerate -m "add documents and wizard" && alembic upgrade head`
- ⚠️ ANTHROPIC_API_KEY debe configurarse en .env para que la generación funcione
- ⚠️ MinIO debe estar corriendo para uploads de imágenes y PDFs

## Nuevos archivos (Sprint 2)
### Backend
- `app/models/document.py` — RequirementDocument, DocumentSection, DocumentComment, ReferenceImage, WizardStep
- `app/core/wizard_seed.py` — 12 pasos wizard (6 dashboard + 6 pipeline)
- `app/core/storage.py` — Cliente MinIO + ensure_buckets()
- `app/services/storage_service.py` — upload_image, upload_pdf, get_signed_url, delete_file
- `app/services/pdf_service.py` — Generación PDF con WeasyPrint
- `app/tasks/generate_document.py` — Celery task + integración Claude
- `app/routers/requirements.py` — Wizard + Images endpoints
- `app/routers/documents.py` — Historial, documento actual, PDF URL

### Frontend
- `app/(dashboard)/projects/[id]/wizard/page.tsx` — Wizard 6 pasos con image upload
- `app/(dashboard)/projects/[id]/document/page.tsx` — Visor con polling
- `components/shared/onboarding-checklist.tsx` — Widget onboarding flotante

## Decisiones técnicas (Sprint 2)
- Claude recibe imágenes via URL firmada (type: url) — MinIO debe ser accesible desde Celery
- PDF generado con CSS inline (WeasyPrint no carga externos)
- Polling en frontend cada 3s mientras document.status === 'draft'
- Onboarding en localStorage + columna User.onboarding_completed para persistencia servidor
