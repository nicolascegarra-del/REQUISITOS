"""
Endpoints de facturación: Checkout, Portal y Webhook de Stripe.
"""
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.plan import Plan
from app.models.subscription import Subscription, SubscriptionStatus
from app.models.user import User
from app.schemas.billing import (
    CheckoutRequest,
    CheckoutResponse,
    PortalResponse,
    SubscriptionResponse,
)
from app.services import stripe_service

router = APIRouter(prefix="/billing", tags=["billing"])

_FRONTEND_URL = "http://localhost:3000"  # Se leerá de settings en producción


@router.post("/checkout", response_model=CheckoutResponse)
async def create_checkout(
    body: CheckoutRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Plan).where(Plan.id == body.plan_id, Plan.is_active == True))
    plan = result.scalar_one_or_none()
    if plan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Plan no encontrado")

    checkout_url = await stripe_service.create_checkout_session(
        user=current_user,
        plan=plan,
        billing_cycle=body.billing_cycle,
        success_url=f"{_FRONTEND_URL}/dashboard/billing?success=1",
        cancel_url=f"{_FRONTEND_URL}/dashboard/billing?canceled=1",
    )
    return CheckoutResponse(checkout_url=checkout_url)


@router.post("/webhook", include_in_schema=False)
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    stripe_signature: str = Header(alias="stripe-signature", default=""),
):
    """Endpoint sin JWT — autenticado por firma Stripe."""
    payload = await request.body()
    await stripe_service.handle_webhook(payload, stripe_signature, db)
    return {"received": True}


@router.get("/portal", response_model=PortalResponse)
async def customer_portal(
    current_user: Annotated[User, Depends(get_current_user)],
):
    portal_url = await stripe_service.create_portal_session(
        user=current_user,
        return_url=f"{_FRONTEND_URL}/dashboard/billing",
    )
    return PortalResponse(portal_url=portal_url)


@router.get("/subscription", response_model=SubscriptionResponse)
async def get_subscription(
    current_user: Annotated[User, Depends(get_current_user)],
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan))
        .where(
            Subscription.user_id == current_user.id,
            Subscription.status == SubscriptionStatus.active,
        )
        .order_by(Subscription.created_at.desc())
        .limit(1)
    )
    sub = result.scalar_one_or_none()

    if sub is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No tienes una suscripción activa",
        )

    return SubscriptionResponse(
        plan_name=sub.plan.name,
        status=sub.status,
        current_period_end=sub.current_period_end,
        billing_cycle=sub.billing_cycle,
    )
