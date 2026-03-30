# Importar todos los modelos para que Alembic los detecte automáticamente
from app.models.plan import Plan
from app.models.user import User, UserRole
from app.models.subscription import Subscription, SubscriptionStatus, BillingCycle
from app.models.usage import UsageTracking
from app.models.audit import AuditLog
from app.models.project import Project, ProjectTemplate, ProjectType, ProjectStatus, Invitation
from app.models.email_config import EmailConfig, EmailProvider

__all__ = [
    "Plan", "User", "UserRole",
    "Subscription", "SubscriptionStatus", "BillingCycle",
    "UsageTracking", "AuditLog",
    "Project", "ProjectTemplate", "ProjectType", "ProjectStatus", "Invitation",
    "EmailConfig", "EmailProvider",
]
