"""
Integración con Stripe: Checkout Sessions, Webhooks y Customer Portal.
"""
import logging
import uuid
from datetime import datetime, timezone

import stripe
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.models.plan import Plan
from app.models.subscription import BillingCycle, Subscription, SubscriptionStatus
from app.models.user import User

logger = logging.getLogger(__name__)


def _stripe_client() -> stripe.StripeClient:
    if not settings.STRIPE_SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Stripe no está configurado",
        )
    return stripe.StripeClient(settings.STRIPE_SECRET_KEY)


async def create_checkout_session(
    user: User,
    plan: Plan,
    billing_cycle: BillingCycle,
    success_url: str,
    cancel_url: str,
) -> str:
    """Crea una Stripe Checkout Session y devuelve la URL."""
    client = _stripe_client()

    price_id = (
        plan.stripe_price_id_monthly
        if billing_cycle == BillingCycle.monthly
        else plan.stripe_price_id_yearly
    )
    if not price_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"El plan {plan.name} no tiene precio de Stripe configurado para ciclo {billing_cycle}",
        )

    # Crear o recuperar Stripe Customer
    customer_id = user.stripe_customer_id
    if not customer_id:
        customer = client.customers.create(params={"email": user.email, "name": user.name})
        customer_id = customer.id

    session = client.checkout.sessions.create(params={
        "customer": customer_id,
        "payment_method_types": ["card"],
        "line_items": [{"price": price_id, "quantity": 1}],
        "mode": "subscription",
        "success_url": success_url,
        "cancel_url": cancel_url,
        "metadata": {
            "user_id": str(user.id),
            "plan_id": str(plan.id),
            "billing_cycle": billing_cycle,
        },
    })
    return session.url


async def create_portal_session(user: User, return_url: str) -> str:
    """Crea una Stripe Customer Portal session."""
    client = _stripe_client()

    if not user.stripe_customer_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No tienes una suscripción activa de Stripe",
        )

    session = client.billing_portal.sessions.create(params={
        "customer": user.stripe_customer_id,
        "return_url": return_url,
    })
    return session.url


async def handle_webhook(payload: bytes, sig_header: str, db: AsyncSession) -> None:
    """Procesa eventos de Stripe Webhook."""
    try:
        event = stripe.Webhook.construct_event(
            payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
        )
    except stripe.error.SignatureVerificationError:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Firma inválida")

    event_type = event["type"]
    data = event["data"]["object"]

    logger.info("Stripe webhook recibido: %s", event_type)

    if event_type == "checkout.session.completed":
        await _handle_checkout_completed(data, db)
    elif event_type == "invoice.payment_succeeded":
        await _handle_payment_succeeded(data, db)
    elif event_type == "invoice.payment_failed":
        await _handle_payment_failed(data, db)
    elif event_type == "customer.subscription.deleted":
        await _handle_subscription_deleted(data, db)
    elif event_type == "customer.subscription.updated":
        await _handle_subscription_updated(data, db)


async def _handle_checkout_completed(data: dict, db: AsyncSession) -> None:
    meta = data.get("metadata", {})
    user_id = meta.get("user_id")
    plan_id = meta.get("plan_id")
    billing_cycle = meta.get("billing_cycle", "monthly")

    if not user_id or not plan_id:
        return

    result = await db.execute(select(User).where(User.id == uuid.UUID(user_id)))
    user = result.scalar_one_or_none()
    if user is None:
        return

    # Guardar stripe_customer_id si no lo tenía
    if not user.stripe_customer_id and data.get("customer"):
        user.stripe_customer_id = data["customer"]

    # Actualizar plan del usuario
    user.plan_id = uuid.UUID(plan_id)

    # Crear/actualizar Subscription
    stripe_sub_id = data.get("subscription")
    sub_data = stripe.Subscription.retrieve(stripe_sub_id) if stripe_sub_id else None

    subscription = Subscription(
        user_id=user.id,
        plan_id=uuid.UUID(plan_id),
        stripe_subscription_id=stripe_sub_id,
        status=SubscriptionStatus.active,
        billing_cycle=BillingCycle(billing_cycle),
        current_period_start=datetime.fromtimestamp(
            sub_data["current_period_start"], tz=timezone.utc
        ) if sub_data else datetime.now(timezone.utc),
        current_period_end=datetime.fromtimestamp(
            sub_data["current_period_end"], tz=timezone.utc
        ) if sub_data else datetime.now(timezone.utc),
    )
    db.add(subscription)
    await db.flush()
    logger.info("Suscripción creada para user=%s plan=%s", user_id, plan_id)


async def _handle_payment_succeeded(data: dict, db: AsyncSession) -> None:
    stripe_sub_id = data.get("subscription")
    if not stripe_sub_id:
        return

    result = await db.execute(
        select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
    sub = result.scalar_one_or_none()
    if sub:
        if data.get("lines", {}).get("data"):
            period = data["lines"]["data"][0].get("period", {})
            if period.get("end"):
                sub.current_period_end = datetime.fromtimestamp(period["end"], tz=timezone.utc)
        sub.status = SubscriptionStatus.active


async def _handle_payment_failed(data: dict, db: AsyncSession) -> None:
    stripe_sub_id = data.get("subscription")
    if not stripe_sub_id:
        return

    result = await db.execute(
        select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
    sub = result.scalar_one_or_none()
    if sub:
        sub.status = SubscriptionStatus.past_due


async def _handle_subscription_deleted(data: dict, db: AsyncSession) -> None:
    stripe_sub_id = data.get("id")
    result = await db.execute(
        select(Subscription).where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
    sub = result.scalar_one_or_none()
    if sub:
        sub.status = SubscriptionStatus.canceled
        # Degradar al plan Free
        free_result = await db.execute(select(Plan).where(Plan.name == "Free"))
        free_plan = free_result.scalar_one_or_none()
        if free_plan:
            user_result = await db.execute(select(User).where(User.id == sub.user_id))
            user = user_result.scalar_one_or_none()
            if user:
                user.plan_id = free_plan.id


async def _handle_subscription_updated(data: dict, db: AsyncSession) -> None:
    stripe_sub_id = data.get("id")
    result = await db.execute(
        select(Subscription)
        .options(selectinload(Subscription.plan))
        .where(Subscription.stripe_subscription_id == stripe_sub_id)
    )
    sub = result.scalar_one_or_none()
    if not sub:
        return

    # Detectar nuevo price_id y actualizar plan
    items = data.get("items", {}).get("data", [])
    if items:
        new_price_id = items[0].get("price", {}).get("id")
        if new_price_id:
            plan_result = await db.execute(
                select(Plan).where(
                    (Plan.stripe_price_id_monthly == new_price_id) |
                    (Plan.stripe_price_id_yearly == new_price_id)
                )
            )
            new_plan = plan_result.scalar_one_or_none()
            if new_plan:
                sub.plan_id = new_plan.id
                user_result = await db.execute(select(User).where(User.id == sub.user_id))
                user = user_result.scalar_one_or_none()
                if user:
                    user.plan_id = new_plan.id
