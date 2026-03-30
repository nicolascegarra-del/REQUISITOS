"""
Seed idempotente — se ejecuta en cada arranque del backend.
Si los datos ya existen, no los duplica ni los modifica.
"""
import logging
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.plan import Plan
from app.models.user import User, UserRole

logger = logging.getLogger(__name__)

# ── Planes iniciales ─────────────────────────────────────────────────────────

INITIAL_PLANS = [
    {
        "name": "Free",
        "price_monthly": 0,
        "price_yearly": 0,
        "limits": {
            "max_projects": 1,
            "max_invites_per_project": 1,
            "pdf_export": False,
            "quality_contracts": False,
            "advanced_exports": False,
            "ai_generations_per_month": 3,
            "lineage_module": False,
            "glossary_module": False,
            "templates_access": False,
            "api_keys_access": False,
        },
    },
    {
        "name": "Pro",
        "price_monthly": 29,
        "price_yearly": 290,
        "limits": {
            "max_projects": 10,
            "max_invites_per_project": 5,
            "pdf_export": True,
            "quality_contracts": True,
            "advanced_exports": False,
            "ai_generations_per_month": 50,
            "lineage_module": True,
            "glossary_module": True,
            "templates_access": True,
            "api_keys_access": False,
        },
    },
    {
        "name": "Business",
        "price_monthly": 79,
        "price_yearly": 790,
        "limits": {
            "max_projects": -1,
            "max_invites_per_project": -1,
            "pdf_export": True,
            "quality_contracts": True,
            "advanced_exports": True,
            "ai_generations_per_month": -1,
            "lineage_module": True,
            "glossary_module": True,
            "templates_access": True,
            "api_keys_access": True,
        },
    },
]


async def seed_database(db: AsyncSession) -> None:
    """
    Siembra datos iniciales necesarios para el funcionamiento del sistema.
    Idempotente: si los datos ya existen, no los duplica.
    """
    from app.core.wizard_seed import seed_wizard_steps

    await _seed_plans(db)
    await _seed_superadmin(db)
    await seed_wizard_steps(db)
    logger.info("Seed completado")


async def _seed_plans(db: AsyncSession) -> None:
    """Crea los planes Free, Pro y Business si no existen."""
    for plan_data in INITIAL_PLANS:
        result = await db.execute(select(Plan).where(Plan.name == plan_data["name"]))
        existing = result.scalar_one_or_none()

        if existing is None:
            plan = Plan(**plan_data)
            db.add(plan)
            logger.info("Plan '%s' creado", plan_data["name"])
        else:
            logger.debug("Plan '%s' ya existe — omitido", plan_data["name"])

    await db.flush()


async def _seed_superadmin(db: AsyncSession) -> None:
    """Crea el usuario superadmin si no existe."""
    from app.core.security import hash_password

    result = await db.execute(
        select(User).where(User.email == settings.SUPERADMIN_EMAIL)
    )
    existing = result.scalar_one_or_none()

    if existing is None:
        superadmin = User(
            email=settings.SUPERADMIN_EMAIL,
            name="Superadmin",
            password_hash=hash_password(settings.SUPERADMIN_PASSWORD),
            role=UserRole.superadmin,
            plan_id=None,  # El superadmin no tiene plan
            is_active=True,
            email_verified=True,  # El superadmin no necesita verificar email
            onboarding_completed=True,
        )
        db.add(superadmin)
        logger.info("Superadmin '%s' creado", settings.SUPERADMIN_EMAIL)
    else:
        logger.debug("Superadmin '%s' ya existe — omitido", settings.SUPERADMIN_EMAIL)

    await db.flush()
