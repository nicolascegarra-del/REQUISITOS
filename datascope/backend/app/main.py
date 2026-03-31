import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings

logger = logging.getLogger(__name__)

app = FastAPI(
    title="DataScope API",
    description="SaaS de gestión de requisitos de proyectos de datos",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
async def startup_event():
    """Ejecuta el seed de datos y crea buckets MinIO en cada arranque (idempotente)."""
    from app.core.database import AsyncSessionLocal
    from app.core.seed import seed_database
    from app.core.storage import ensure_buckets

    # Crear buckets MinIO
    try:
        await ensure_buckets()
    except Exception as e:
        logger.warning("No se pudieron crear los buckets de MinIO: %s", e)

    # Seed de datos
    async with AsyncSessionLocal() as db:
        try:
            await seed_database(db)
            await db.commit()
        except Exception as e:
            logger.error("Error en seed: %s", e)
            await db.rollback()


# ── Routers ──────────────────────────────────────────────────────────────────
from app.routers import (  # noqa: E402
    auth, projects, billing, admin, requirements, documents,
    comments, invitations, notifications, lineage, glossary, templates, export,
)

app.include_router(auth.router)
app.include_router(projects.router)
app.include_router(billing.router)
app.include_router(admin.router)
app.include_router(requirements.router)
app.include_router(documents.router)
app.include_router(comments.router)
app.include_router(invitations.router)
app.include_router(notifications.router)
app.include_router(lineage.router)
app.include_router(glossary.router)
app.include_router(templates.router)
app.include_router(export.router)


@app.get("/health", tags=["health"])
async def health_check():
    return {"status": "ok", "service": "datascope-backend"}
