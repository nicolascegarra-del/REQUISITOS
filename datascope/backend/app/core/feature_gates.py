"""
Feature Gates — Sistema centralizado de límites por plan. ⚠️ CRÍTICO

Todos los límites de plan se verifican SIEMPRE aquí antes de ejecutar la acción.
Nunca duplicar esta lógica en los routers.
"""
from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.models.usage import UsageTracking

# Descripción de cada feature para mensajes de error
GATED_FEATURES: dict[str, str] = {
    "max_projects": "Límite de proyectos",
    "max_invites_per_project": "Límite de invitados por proyecto",
    "pdf_export": "Exportar PDF",
    "quality_contracts": "Módulo de calidad",
    "advanced_exports": "Exports GE/SQL",
    "ai_generations_per_month": "Generaciones IA mensuales",
    "lineage_module": "Módulo de linaje de datos",
    "glossary_module": "Módulo de glosario",
    "templates_access": "Usar plantillas de proyecto",
    "api_keys_access": "API Keys para integraciones",
}


def _get_user_limits(user: User) -> dict[str, Any]:
    """Extrae los límites del plan del usuario. Superadmin tiene todo ilimitado."""
    if user.role == "superadmin":
        return {k: True if isinstance(v, bool) else -1 for k, v in GATED_FEATURES.items()}
    if user.plan is None or user.plan.limits is None:
        return {}
    return user.plan.limits


def _current_period() -> str:
    """Devuelve el período actual en formato YYYY-MM."""
    return datetime.now(timezone.utc).strftime("%Y-%m")


def _raise_limit_reached(feature: str, limit: int, current: int) -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "LIMIT_REACHED",
            "feature": feature,
            "limit": limit,
            "current": current,
            "upgrade_required": True,
        },
    )


def _raise_feature_locked(feature: str) -> None:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail={
            "code": "FEATURE_LOCKED",
            "feature": feature,
            "upgrade_required": True,
        },
    )


# ── Gates de contadores ──────────────────────────────────────────────────────

async def gate_max_projects(user: User, db: AsyncSession) -> None:
    """Verifica que el usuario no haya alcanzado su límite de proyectos."""
    limits = _get_user_limits(user)
    max_projects = limits.get("max_projects", 0)
    if max_projects == -1:  # ilimitado
        return

    from app.models.project import Project
    result = await db.execute(
        select(func.count()).select_from(Project).where(
            Project.owner_id == user.id,
            Project.deleted_at.is_(None),
        )
    )
    current = result.scalar_one()
    if current >= max_projects:
        _raise_limit_reached("max_projects", max_projects, current)


async def gate_max_invites(user: User, project_id, db: AsyncSession) -> None:
    """Verifica que el proyecto no haya alcanzado el límite de invitados."""
    limits = _get_user_limits(user)
    max_invites = limits.get("max_invites_per_project", 0)
    if max_invites == -1:
        return

    from app.models.project import Invitation
    result = await db.execute(
        select(func.count()).select_from(Invitation).where(
            Invitation.project_id == project_id,
            Invitation.used_at.is_(None),
        )
    )
    current = result.scalar_one()
    if current >= max_invites:
        _raise_limit_reached("max_invites_per_project", max_invites, current)


async def gate_ai_generations(user: User, db: AsyncSession) -> None:
    """Verifica que el usuario no haya superado su límite mensual de generaciones IA."""
    limits = _get_user_limits(user)
    max_gen = limits.get("ai_generations_per_month", 0)
    if max_gen == -1:
        return

    current = await get_usage(user.id, "ai_generations", db)
    if current >= max_gen:
        _raise_limit_reached("ai_generations_per_month", max_gen, current)


# ── Gates booleanos ──────────────────────────────────────────────────────────

async def gate_pdf_export(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("pdf_export", False):
        _raise_feature_locked("pdf_export")


async def gate_quality_contracts(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("quality_contracts", False):
        _raise_feature_locked("quality_contracts")


async def gate_advanced_exports(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("advanced_exports", False):
        _raise_feature_locked("advanced_exports")


async def gate_lineage_module(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("lineage_module", False):
        _raise_feature_locked("lineage_module")


async def gate_glossary_module(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("glossary_module", False):
        _raise_feature_locked("glossary_module")


async def gate_templates_access(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("templates_access", False):
        _raise_feature_locked("templates_access")


async def gate_api_keys_access(user: User, db: AsyncSession) -> None:
    limits = _get_user_limits(user)
    if not limits.get("api_keys_access", False):
        _raise_feature_locked("api_keys_access")


# ── Usage Tracking helpers ───────────────────────────────────────────────────

async def increment_usage(user_id, metric: str, db: AsyncSession) -> None:
    """Incrementa el contador de uso para el período actual (upsert)."""
    period = _current_period()

    result = await db.execute(
        select(UsageTracking).where(
            UsageTracking.user_id == user_id,
            UsageTracking.metric == metric,
            UsageTracking.period == period,
        )
    )
    tracking = result.scalar_one_or_none()

    if tracking is None:
        db.add(UsageTracking(user_id=user_id, metric=metric, period=period, count=1))
    else:
        tracking.count += 1

    await db.flush()


async def get_usage(user_id, metric: str, db: AsyncSession) -> int:
    """Lee el contador de uso para el período actual."""
    period = _current_period()

    result = await db.execute(
        select(UsageTracking.count).where(
            UsageTracking.user_id == user_id,
            UsageTracking.metric == metric,
            UsageTracking.period == period,
        )
    )
    count = result.scalar_one_or_none()
    return count or 0
