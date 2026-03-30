"""
Endpoints de autenticación: registro, verificación de email, login, recuperación de contraseña.
"""
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.models.audit import AuditLog
from app.models.plan import Plan
from app.models.user import User, UserRole
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    LoginResponse,
    MessageResponse,
    RegisterRequest,
    ResendVerificationRequest,
    ResetPasswordRequest,
    UserResponse,
    VerifyEmailRequest,
)
from app.services.email_service import email_service

router = APIRouter(prefix="/auth", tags=["auth"])


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def _get_free_plan(db: AsyncSession) -> Plan:
    result = await db.execute(select(Plan).where(Plan.name == "Free"))
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=500, detail="Plan Free no encontrado — ejecuta el seed")
    return plan


def _build_user_response(user: User) -> UserResponse:
    plan_response = None
    if user.plan:
        plan_response = {
            "name": user.plan.name,
            "limits": user.plan.limits,
        }
    return UserResponse(
        id=str(user.id),
        email=user.email,
        name=user.name,
        role=user.role,
        email_verified=user.email_verified,
        plan=plan_response,
    )


@router.post("/register", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    # Verificar si el email ya está en uso
    result = await db.execute(select(User).where(User.email == body.email))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe una cuenta con ese email",
        )

    free_plan = await _get_free_plan(db)
    verify_token = str(uuid.uuid4())

    user = User(
        email=body.email,
        name=body.name,
        password_hash=hash_password(body.password),
        role=UserRole.analyst,
        plan_id=free_plan.id,
        is_active=True,
        email_verified=False,
        email_verify_token=verify_token,
    )
    db.add(user)
    await db.flush()  # Para obtener user.id antes del commit

    db.add(AuditLog(
        user_id=user.id,
        action="user.registered",
        resource_type="user",
        resource_id=user.id,
        metadata_={"email": user.email},
        ip_address=_get_client_ip(request),
    ))

    await email_service.send(
        to=user.email,
        template="verify_email",
        context={"name": user.name, "token": verify_token},
    )

    return MessageResponse(message="Revisa tu email para verificar tu cuenta")


@router.post("/verify-email", response_model=LoginResponse)
async def verify_email(
    body: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(
            User.email_verify_token == body.token,
            User.deleted_at.is_(None),
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token de verificación inválido o ya utilizado",
        )

    user.email_verified = True
    user.email_verify_token = None

    access_token = create_access_token(user.id, user.role)
    return LoginResponse(access_token=access_token, user=_build_user_response(user))


@router.post("/resend-verification", response_model=MessageResponse)
async def resend_verification(
    body: ResendVerificationRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.email == body.email, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    # No revelar si el email existe o no
    if user and not user.email_verified:
        user.email_verify_token = str(uuid.uuid4())
        await email_service.send(
            to=user.email,
            template="verify_email",
            context={"name": user.name, "token": user.email_verify_token},
        )

    return MessageResponse(message="Si el email existe y no está verificado, recibirás un nuevo enlace")


@router.post("/forgot-password", response_model=MessageResponse)
async def forgot_password(
    body: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(User.email == body.email, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    # Siempre responder OK — no revelar si el email existe
    if user and user.is_active:
        user.password_reset_token = str(uuid.uuid4())
        user.password_reset_expires = datetime.now(timezone.utc) + timedelta(hours=1)
        await email_service.send(
            to=user.email,
            template="password_reset",
            context={"name": user.name, "token": user.password_reset_token},
        )

    return MessageResponse(message="Si el email existe, recibirás instrucciones para restablecer tu contraseña")


@router.post("/reset-password", response_model=MessageResponse)
async def reset_password(
    body: ResetPasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(User).where(
            User.password_reset_token == body.token,
            User.deleted_at.is_(None),
        )
    )
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Token inválido o ya utilizado",
        )

    now = datetime.now(timezone.utc)
    expires = user.password_reset_expires
    if expires is None or (expires.tzinfo is None and expires.replace(tzinfo=timezone.utc) < now) or (expires.tzinfo is not None and expires < now):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El enlace de recuperación ha expirado. Solicita uno nuevo.",
        )

    user.password_hash = hash_password(body.new_password)
    user.password_reset_token = None
    user.password_reset_expires = None

    db.add(AuditLog(
        user_id=user.id,
        action="user.password_reset",
        resource_type="user",
        resource_id=user.id,
        metadata_={},
        ip_address=_get_client_ip(request),
    ))

    await email_service.send(
        to=user.email,
        template="password_changed",
        context={"name": user.name},
    )

    return MessageResponse(message="Contraseña actualizada correctamente")


@router.post("/login", response_model=LoginResponse)
async def login(
    body: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy.orm import selectinload

    result = await db.execute(
        select(User)
        .options(selectinload(User.plan))
        .where(User.email == body.email, User.deleted_at.is_(None))
    )
    user = result.scalar_one_or_none()

    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email o contraseña incorrectos",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Cuenta desactivada. Contacta con soporte.",
        )

    if not user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Verifica tu email antes de continuar",
        )

    db.add(AuditLog(
        user_id=user.id,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        metadata_={},
        ip_address=_get_client_ip(request),
    ))

    access_token = create_access_token(user.id, user.role)
    return LoginResponse(access_token=access_token, user=_build_user_response(user))


@router.get("/me", response_model=UserResponse)
async def me(
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy.orm import selectinload

    result = await db.execute(
        select(User)
        .options(selectinload(User.plan))
        .where(User.id == current_user.id)
    )
    user = result.scalar_one()
    return _build_user_response(user)
