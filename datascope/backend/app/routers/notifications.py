"""
Endpoints de notificaciones in-app con SSE.

GET  /notifications              → Últimas 50 notificaciones del usuario
PATCH /notifications/{id}/read   → Marcar como leída
POST  /notifications/read-all    → Marcar todas como leídas
GET  /notifications/stream       → SSE endpoint (text/event-stream)
"""
import asyncio
import json
import logging
import uuid
from typing import Annotated, AsyncGenerator, Optional

from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal, get_db
from app.core.security import get_current_user
from app.models.notification import Notification
from app.models.user import User

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/notifications", tags=["notifications"])


# ── Schemas ──────────────────────────────────────────────────────────────────

class NotificationResponse(BaseModel):
    id: str
    type: str
    title: str
    body: str
    resource_type: str
    resource_id: Optional[str]
    is_read: bool
    created_at: str

    model_config = {"from_attributes": True}


def _to_response(n: Notification) -> NotificationResponse:
    return NotificationResponse(
        id=str(n.id),
        type=n.type,
        title=n.title,
        body=n.body,
        resource_type=n.resource_type,
        resource_id=str(n.resource_id) if n.resource_id else None,
        is_read=n.is_read,
        created_at=n.created_at.isoformat(),
    )


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.get("", response_model=list[NotificationResponse])
async def list_notifications(
    unread_only: bool = False,
    current_user: Annotated[User, Depends(get_current_user)] = None,  # type: ignore[assignment]
    db: AsyncSession = Depends(get_db),
):
    """Devuelve las últimas 50 notificaciones del usuario."""
    query = (
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .limit(50)
    )
    if unread_only:
        query = query.where(Notification.is_read == False)  # noqa: E712

    result = await db.execute(query)
    return [_to_response(n) for n in result.scalars().all()]


@router.patch("/{notification_id}/read", response_model=NotificationResponse)
async def mark_read(
    notification_id: uuid.UUID,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == current_user.id,
        )
    )
    notification = result.scalar_one_or_none()
    if notification is None:
        raise HTTPException(status_code=404, detail="Notificación no encontrada")

    notification.is_read = True
    await db.commit()
    await db.refresh(notification)
    return _to_response(notification)


@router.post("/read-all", status_code=status.HTTP_200_OK)
async def mark_all_read(
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    await db.execute(
        update(Notification)
        .where(Notification.user_id == current_user.id, Notification.is_read == False)  # noqa: E712
        .values(is_read=True)
    )
    await db.commit()
    return {"message": "Todas las notificaciones marcadas como leídas"}


@router.get("/stream")
async def notification_stream(
    current_user: Annotated[User, Depends(get_current_user)],
):
    """
    SSE endpoint. Mantiene la conexión abierta y emite eventos cuando
    hay nuevas notificaciones para el usuario autenticado.
    Usa Redis pub/sub para recibir eventos en tiempo real.
    """
    user_id = str(current_user.id)

    async def event_generator() -> AsyncGenerator[str, None]:
        # Intentar usar Redis pub/sub; si no está disponible, usar polling
        try:
            import redis.asyncio as redis_async
            from app.core.config import settings

            r = redis_async.from_url(settings.REDIS_URL, decode_responses=True)
            pubsub = r.pubsub()
            channel = f"notifications:{user_id}"
            await pubsub.subscribe(channel)

            # Enviar ping inicial para confirmar conexión
            yield "event: connected\ndata: {}\n\n"

            async for message in pubsub.listen():
                if message["type"] == "message":
                    yield f"event: notification\ndata: {message['data']}\n\n"
                # Keepalive cada 30s
                await asyncio.sleep(0)

        except Exception:
            # Fallback: polling cada 5s si Redis no está disponible
            last_id: Optional[uuid.UUID] = None
            yield "event: connected\ndata: {}\n\n"

            while True:
                try:
                    async with AsyncSessionLocal() as db:
                        query = (
                            select(Notification)
                            .where(
                                Notification.user_id == uuid.UUID(user_id),
                                Notification.is_read == False,  # noqa: E712
                            )
                            .order_by(Notification.created_at.desc())
                            .limit(5)
                        )
                        result = await db.execute(query)
                        notifications = result.scalars().all()

                        for n in notifications:
                            if last_id is None or n.id != last_id:
                                last_id = n.id
                                data = json.dumps(_to_response(n).model_dump())
                                yield f"event: notification\ndata: {data}\n\n"

                except Exception as e:
                    logger.warning("SSE polling error: %s", e)

                await asyncio.sleep(5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ── Helper para crear notificaciones desde otros módulos ─────────────────────

async def create_notification(
    user_id: uuid.UUID,
    type: str,
    title: str,
    body: str,
    resource_type: str = "",
    resource_id: Optional[uuid.UUID] = None,
    db: AsyncSession = None,
) -> None:
    """
    Crea una notificación y la publica en Redis para SSE en tiempo real.
    Si no hay sesión de BD disponible, crea una nueva.
    """
    async def _create(session: AsyncSession) -> Notification:
        notification = Notification(
            user_id=user_id,
            type=type,
            title=title,
            body=body,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        session.add(notification)
        await session.flush()
        return notification

    if db is not None:
        notification = await _create(db)
    else:
        async with AsyncSessionLocal() as session:
            notification = await _create(session)
            await session.commit()
            await session.refresh(notification)

    # Publicar en Redis para SSE en tiempo real
    try:
        import redis.asyncio as redis_async
        from app.core.config import settings

        r = redis_async.from_url(settings.REDIS_URL, decode_responses=True)
        channel = f"notifications:{user_id}"
        data = json.dumps(_to_response(notification).model_dump())
        await r.publish(channel, data)
        await r.aclose()
    except Exception as e:
        logger.warning("No se pudo publicar notificación en Redis: %s", e)
        # La notificación ya está en BD — el cliente la recibirá al recargar
