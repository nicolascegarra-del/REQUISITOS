# DataScope — Progreso de Desarrollo

## Sprint actual: 1
## Última tarea completada: 1.11 (Sprint 1 completo)
## Fecha última actualización: 2026-03-30

## Completado
- [x] 1.1 — Estructura del monorepo y Docker Compose
- [x] 1.2 — Modelos SQLAlchemy + Alembic (Plan, User, Subscription, UsageTracking, AuditLog)
- [x] 1.3 — Seed automático en startup de FastAPI (planes + superadmin)
- [x] 1.4 — Core de seguridad + Auth endpoints (register, verify-email, login, forgot/reset password, /me)
- [x] 1.5 — Feature Gates (core/feature_gates.py — todos los gates + increment/get_usage)
- [x] 1.6 — CRUD de Proyectos (modelos Project/ProjectTemplate/Invitation + router)
- [x] 1.7 — Integración Stripe completa (checkout, webhook, portal, subscription)
- [x] 1.8 — EmailConfig + Email Service dinámico (modelo + admin router + email_service)
- [x] 1.9 — Frontend: Auth + Dashboard base (login, register, sidebar, UpgradeModal, api-client)
- [x] 1.10 — Frontend: Proyectos CRUD (lista, nuevo proyecto, detalle)
- [x] 1.11 — Frontend: Verify email, forgot password, reset password

## En progreso
(ninguno — Sprint 1 completado)

## Pendiente
- [ ] SPRINT 2 — Wizard + IA + Imágenes (ver sprint_plan.md)

## Bloqueantes
- ⚠️ La migración inicial de Alembic debe ejecutarse manualmente: `docker-compose exec backend alembic upgrade head`
- ⚠️ Stripe requiere configurar stripe_price_id_monthly/yearly en los planes via admin o seed
- ⚠️ FERNET_KEY debe generarse antes del primer arranque (ver .env.example)

## Decisiones tomadas
- Tailwind CSS v4 con `@theme` en globals.css (API nativa)
- Next.js 15 con `output: "standalone"` para Docker optimizado
- Access token en memoria (Zustand), refresh via cookie HttpOnly gestionada por el servidor
- Soft delete con SoftDeleteMixin reutilizable para User y Project
- Feature gates centralizados en core/feature_gates.py — siempre se aplican en backend
- Email service sin config → silencia el envío y loguea la omisión (no lanza excepción)
- Middleware Next.js verifica cookie de sesión ligera `ds_session` para proteger rutas del dashboard

## Archivos clave
- `backend/app/core/feature_gates.py` — CRÍTICO: límites por plan
- `backend/app/core/security.py` — JWT + bcrypt + dependencias FastAPI
- `backend/app/core/seed.py` — seed idempotente de planes y superadmin
- `frontend/src/lib/api-client.ts` — intercepta errores 403 y dispara UpgradeModal
- `frontend/src/stores/auth-store.ts` — token en memoria con Zustand
