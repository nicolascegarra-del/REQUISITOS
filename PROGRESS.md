# DataScope — Progreso de Desarrollo

## Sprint actual: 3
## Última tarea completada: 3.7 (Sprint 3 completo)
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

### Sprint 3
- [x] 3.1 — Endpoints Secciones y Comentarios (GET/PATCH sections, GET/POST/PATCH/resolve comments)
- [x] 3.2 — Endpoints de Aprobación y Rechazo (firma digital: email + IP + timestamp)
- [x] 3.3 — Endpoint de Regeneración (nueva versión, comentarios no resueltos como change_request)
- [x] 3.4 — Frontend: Visor de Documento completo (VersionTimeline, SectionBlock + comentarios, ApproveDialog, RegenerateDialog)
- [x] 3.5 — Acceso público del cliente (POST/GET /invitations, accept, página /invite/[token])
- [x] 3.6 — Notificaciones in-app SSE (Notification model, endpoints CRUD + stream, NotificationBell en sidebar)
- [x] 3.7 — Archivado de proyectos (PATCH archive/unarchive, filtro ?archived=, UI toggle y botón en detalle)

## En progreso
(ninguno — Sprint 3 completado)

## Pendiente
- [ ] SPRINT 4 — Linaje de Datos + Glosario + Plantillas (ver sprint_plan.md)

## Bloqueantes
- ⚠️ Migración Alembic pendiente: `alembic revision --autogenerate -m "add notifications" && alembic upgrade head`
- ⚠️ ANTHROPIC_API_KEY debe configurarse en .env para que la generación funcione
- ⚠️ MinIO debe estar corriendo para uploads de imágenes y PDFs
- ⚠️ redis-py[asyncio] debe estar instalado para el SSE con Redis pub/sub

## Nuevos archivos (Sprint 3)
### Backend
- `app/models/notification.py` — Notification model
- `app/routers/comments.py` — Secciones + comentarios (6 endpoints)
- `app/routers/invitations.py` — POST/GET/accept invitaciones
- `app/routers/notifications.py` — CRUD + SSE stream + helper create_notification
- Modificado `app/routers/documents.py` — approve, reject, regenerate
- Modificado `app/routers/projects.py` — archive, unarchive, filtro ?archived=
- Modificado `app/tasks/generate_document.py` — previous_version_summary + change_request

### Frontend
- `app/(dashboard)/projects/[id]/document/page.tsx` — Visor completo (reescrito)
- `app/(dashboard)/projects/[id]/page.tsx` — Botón archivar/desarchivar
- `app/(dashboard)/projects/page.tsx` — Toggle ver archivados
- `app/invite/[token]/page.tsx` — Página pública de invitación
- `components/shared/notification-bell.tsx` — Campana con SSE + dropdown

## Decisiones técnicas (Sprint 3)
- SSE usa Redis pub/sub cuando está disponible; fallback a polling cada 5s
- Firma digital de aprobación: email + IP + timestamp almacenados en RequirementDocument
- Comentarios no resueltos se pasan a Claude como change_request en regeneraciones
- Invitación crea usuario con role='client' y email_verified=True si no existe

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
