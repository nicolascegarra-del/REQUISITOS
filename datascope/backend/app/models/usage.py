import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class UsageTracking(Base):
    """
    Contador de uso por usuario, métrica y período mensual.
    UNIQUE (user_id, metric, period) garantiza un solo registro por combinación.
    """
    __tablename__ = "usage_tracking"
    __table_args__ = (
        UniqueConstraint("user_id", "metric", "period", name="uq_usage_user_metric_period"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        server_default=func.gen_random_uuid(),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    metric: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        # Valores: 'projects_created' | 'ai_generations' | 'pdfs_exported'
    )
    period: Mapped[str] = mapped_column(
        String(7),
        nullable=False,
        # Formato: '2025-01' (YYYY-MM)
    )
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )

    # Relaciones
    user: Mapped["User"] = relationship("User", back_populates="usage_tracking")

    def __repr__(self) -> str:
        return f"<UsageTracking user={self.user_id} {self.metric}={self.count} ({self.period})>"
