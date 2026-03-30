from datetime import datetime
from typing import Optional
from pydantic import BaseModel
from app.models.subscription import BillingCycle, SubscriptionStatus


class CheckoutRequest(BaseModel):
    plan_id: str
    billing_cycle: BillingCycle


class CheckoutResponse(BaseModel):
    checkout_url: str


class PortalResponse(BaseModel):
    portal_url: str


class SubscriptionResponse(BaseModel):
    plan_name: str
    status: SubscriptionStatus
    current_period_end: datetime
    billing_cycle: BillingCycle
