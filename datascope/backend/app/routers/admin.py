"""
Panel de superadmin — configuración de email y otras configuraciones globales.
"""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.encryption import decrypt_if_set, encrypt_if_set
from app.core.security import require_role
from app.models.email_config import EmailConfig, EmailProvider
from app.models.user import User

router = APIRouter(prefix="/admin", tags=["admin"])

_superadmin = require_role("superadmin")


# ── Schemas ──────────────────────────────────────────────────────────────────

class EmailConfigRequest(BaseModel):
    provider: EmailProvider
    from_name: str
    from_email: EmailStr
    reply_to: Optional[str] = None
    resend_api_key: Optional[str] = None
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False


class EmailConfigResponse(BaseModel):
    id: str
    provider: EmailProvider
    is_active: bool
    from_name: str
    from_email: str
    reply_to: Optional[str] = None
    resend_api_key: Optional[str] = None   # Siempre '***' en responses
    smtp_host: Optional[str] = None
    smtp_port: Optional[int] = None
    smtp_user: Optional[str] = None
    smtp_password: Optional[str] = None    # Siempre '***' en responses
    smtp_use_tls: bool
    smtp_use_ssl: bool


def _mask_config(config: EmailConfig) -> EmailConfigResponse:
    """Enmascara campos sensibles antes de devolver al cliente."""
    return EmailConfigResponse(
        id=str(config.id),
        provider=config.provider,
        is_active=config.is_active,
        from_name=config.from_name,
        from_email=config.from_email,
        reply_to=config.reply_to,
        resend_api_key="***" if config.resend_api_key else None,
        smtp_host=config.smtp_host,
        smtp_port=config.smtp_port,
        smtp_user=config.smtp_user,
        smtp_password="***" if config.smtp_password else None,
        smtp_use_tls=config.smtp_use_tls,
        smtp_use_ssl=config.smtp_use_ssl,
    )


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("/settings/email", response_model=EmailConfigResponse)
async def get_email_config(
    current_user: Annotated[User, Depends(_superadmin)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EmailConfig).where(EmailConfig.is_active == True))
    config = result.scalar_one_or_none()
    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sin configuración de email activa")
    return _mask_config(config)


@router.put("/settings/email", response_model=EmailConfigResponse)
async def upsert_email_config(
    body: EmailConfigRequest,
    current_user: Annotated[User, Depends(_superadmin)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EmailConfig).where(EmailConfig.is_active == True))
    config = result.scalar_one_or_none()

    if config is None:
        config = EmailConfig(updated_by=current_user.id)
        db.add(config)

    config.provider = body.provider
    config.from_name = body.from_name
    config.from_email = body.from_email
    config.reply_to = body.reply_to
    config.smtp_host = body.smtp_host
    config.smtp_port = body.smtp_port
    config.smtp_user = body.smtp_user
    config.smtp_use_tls = body.smtp_use_tls
    config.smtp_use_ssl = body.smtp_use_ssl
    config.is_active = True
    config.updated_by = current_user.id

    # Cifrar campos sensibles — solo actualizar si se proporcionó un valor nuevo
    if body.resend_api_key and body.resend_api_key != "***":
        config.resend_api_key = encrypt_if_set(body.resend_api_key)
    if body.smtp_password and body.smtp_password != "***":
        config.smtp_password = encrypt_if_set(body.smtp_password)

    await db.flush()
    return _mask_config(config)


@router.post("/settings/email/test", status_code=status.HTTP_200_OK)
async def test_email_config(
    current_user: Annotated[User, Depends(_superadmin)],
    db: AsyncSession = Depends(get_db),
):
    """Envía un email de prueba usando la configuración activa."""
    from app.services.email_service import EmailService

    result = await db.execute(select(EmailConfig).where(EmailConfig.is_active == True))
    config = result.scalar_one_or_none()

    if config is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sin configuración de email activa")

    service = EmailService()
    sent = await service.send(
        to=config.from_email,
        template="verify_email",
        context={"name": "Superadmin", "token": "test-token"},
    )

    if sent:
        return {"message": "Email de prueba enviado correctamente"}
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No se pudo enviar el email de prueba. Revisa la configuración.",
        )


@router.delete("/settings/email", status_code=status.HTTP_204_NO_CONTENT)
async def delete_email_config(
    current_user: Annotated[User, Depends(_superadmin)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(EmailConfig).where(EmailConfig.is_active == True))
    config = result.scalar_one_or_none()
    if config:
        config.is_active = False
