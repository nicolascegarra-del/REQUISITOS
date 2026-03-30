"""
Endpoints de invitaciones de cliente.

POST /invitations               → Owner invita a un cliente al proyecto
GET  /invitations/{token}       → Verificar token (público, sin JWT)
POST /invitations/{token}/accept → Cliente acepta invitación (sin JWT)
"""
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.feature_gates import gate_max_invites
from app.core.security import get_current_user, hash_password
from app.models.audit import AuditLog
from app.models.project import Invitation, Project
from app.models.user import User, UserRole
from app.services.email_service import EmailService

router = APIRouter(tags=["invitations"])
email_service = EmailService()


class InviteBody(BaseModel):
    email: EmailStr
    project_id: uuid.UUID


class InvitationInfoResponse(BaseModel):
    project_name: str
    inviter_name: str
    valid: bool
    already_has_account: bool


class AcceptInviteBody(BaseModel):
    name: str
    password: str


@router.post(
    "/invitations",
    status_code=status.HTTP_201_CREATED,
    summary="Invitar cliente a un proyecto",
)
async def create_invitation(
    body: InviteBody,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    """Solo el owner del proyecto puede invitar. Gate: max_invites_per_project."""
    # Cargar proyecto
    result = await db.execute(
        select(Project)
        .options(selectinload(Project.owner))
        .where(Project.id == body.project_id, Project.deleted_at.is_(None))
    )
    project = result.scalar_one_or_none()
    if project is None:
        raise HTTPException(status_code=404, detail="Proyecto no encontrado")

    if project.owner_id != current_user.id and current_user.role != "superadmin":
        raise HTTPException(status_code=403, detail="Solo el owner puede invitar colaboradores")

    # Gate: límite de invitados
    user_result = await db.execute(
        select(User).options(selectinload(User.plan)).where(User.id == current_user.id)
    )
    user_with_plan = user_result.scalar_one()
    await gate_max_invites(user_with_plan, body.project_id, db)

    # Verificar si el email ya tiene cuenta
    existing_user_result = await db.execute(
        select(User).where(User.email == body.email, User.deleted_at.is_(None))
    )
    existing_user = existing_user_result.scalar_one_or_none()

    token = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(days=7)

    invitation = Invitation(
        project_id=body.project_id,
        email=body.email,
        token=token,
        expires_at=expires_at,
    )
    db.add(invitation)

    # Si el usuario ya existe → vincularlo directamente como client_id
    if existing_user:
        project.client_id = existing_user.id

    db.add(AuditLog(
        user_id=current_user.id,
        action="invitation.sent",
        resource_type="invitation",
        resource_id=None,
        metadata_={"email": body.email, "project_id": str(body.project_id)},
    ))

    await db.commit()

    # Enviar email con el link de invitación
    await email_service.send(
        to=body.email,
        template="invitation",
        context={
            "project_name": project.name,
            "token": token,
        },
        db=db,
    )

    return {
        "message": "Invitación enviada",
        "token": token,
        "expires_at": expires_at.isoformat(),
        "user_already_registered": existing_user is not None,
    }


@router.get(
    "/invitations/{token}",
    response_model=InvitationInfoResponse,
    summary="Verificar token de invitación (público)",
)
async def get_invitation_info(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    """Endpoint público (sin JWT). Devuelve info del proyecto e invitante."""
    result = await db.execute(
        select(Invitation)
        .options(selectinload(Invitation.project))
        .where(Invitation.token == token)
    )
    invitation = result.scalar_one_or_none()
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitación no encontrada")

    now = datetime.now(timezone.utc)
    valid = invitation.used_at is None and invitation.expires_at > now

    # Cargar el owner del proyecto
    owner_result = await db.execute(
        select(User).where(User.id == invitation.project.owner_id)
    )
    owner = owner_result.scalar_one_or_none()

    # Verificar si el email ya tiene cuenta
    user_result = await db.execute(
        select(User).where(User.email == invitation.email, User.deleted_at.is_(None))
    )
    has_account = user_result.scalar_one_or_none() is not None

    return InvitationInfoResponse(
        project_name=invitation.project.name,
        inviter_name=owner.name if owner else "Analista",
        valid=valid,
        already_has_account=has_account,
    )


@router.post(
    "/invitations/{token}/accept",
    status_code=status.HTTP_200_OK,
    summary="Aceptar invitación y crear cuenta si es necesario",
)
async def accept_invitation(
    token: str,
    body: AcceptInviteBody,
    db: AsyncSession = Depends(get_db),
):
    """
    Público (sin JWT). Si el cliente no tiene cuenta, la crea con rol 'client'.
    Vincula al usuario como client_id del proyecto y marca la invitación como usada.
    """
    result = await db.execute(
        select(Invitation)
        .options(selectinload(Invitation.project))
        .where(Invitation.token == token)
    )
    invitation = result.scalar_one_or_none()
    if invitation is None:
        raise HTTPException(status_code=404, detail="Invitación no encontrada")

    now = datetime.now(timezone.utc)
    if invitation.used_at is not None:
        raise HTTPException(status_code=400, detail="Esta invitación ya fue utilizada")
    if invitation.expires_at <= now:
        raise HTTPException(status_code=400, detail="Esta invitación ha expirado")

    # Buscar o crear usuario
    user_result = await db.execute(
        select(User).where(User.email == invitation.email, User.deleted_at.is_(None))
    )
    user = user_result.scalar_one_or_none()

    if user is None:
        user = User(
            name=body.name,
            email=invitation.email,
            hashed_password=hash_password(body.password),
            role=UserRole.client,
            email_verified=True,  # Email verificado por el token de invitación
        )
        db.add(user)
        await db.flush()

    # Vincular al proyecto
    invitation.project.client_id = user.id
    invitation.used_at = now

    db.add(AuditLog(
        user_id=user.id,
        action="invitation.accepted",
        resource_type="invitation",
        resource_id=invitation.id,
        metadata_={"project_id": str(invitation.project_id)},
    ))

    await db.commit()

    return {
        "message": "Invitación aceptada",
        "project_id": str(invitation.project_id),
        "redirect_to": f"/dashboard/projects/{invitation.project_id}/document",
    }
