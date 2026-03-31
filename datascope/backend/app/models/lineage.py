import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.base import TimestampMixin


class DataTable(Base, TimestampMixin):
    """
    Tabla de datos documentada en el linaje del proyecto.
    columns_json: [{"name": str, "type": str, "description": str}]
    """
    __tablename__ = "data_tables"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    source_system: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    owner: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    update_frequency: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    columns_json: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)

    project: Mapped["Project"] = relationship("Project")
    source_dependencies: Mapped[list["TableDependency"]] = relationship(
        "TableDependency", foreign_keys="TableDependency.source_table_id",
        back_populates="source_table", cascade="all, delete-orphan",
    )
    target_dependencies: Mapped[list["TableDependency"]] = relationship(
        "TableDependency", foreign_keys="TableDependency.target_table_id",
        back_populates="target_table",
    )

    def __repr__(self) -> str:
        return f"<DataTable {self.name} project={self.project_id}>"


class TableDependency(Base, TimestampMixin):
    """
    Relación entre dos tablas: origen → destino con tipo de join y condición.
    """
    __tablename__ = "table_dependencies"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    source_table_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("data_tables.id", ondelete="CASCADE"),
        nullable=False,
    )
    target_table_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("data_tables.id", ondelete="CASCADE"),
        nullable=False,
    )
    # INNER JOIN | LEFT JOIN | RIGHT JOIN | FULL JOIN | CROSS JOIN
    join_type: Mapped[str] = mapped_column(String(50), nullable=False, default="INNER JOIN")
    join_condition: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    project: Mapped["Project"] = relationship("Project")
    source_table: Mapped["DataTable"] = relationship(
        "DataTable", foreign_keys=[source_table_id], back_populates="source_dependencies",
    )
    target_table: Mapped["DataTable"] = relationship(
        "DataTable", foreign_keys=[target_table_id], back_populates="target_dependencies",
    )

    def __repr__(self) -> str:
        return f"<TableDependency {self.source_table_id} → {self.target_table_id}>"


class KpiDefinition(Base, TimestampMixin):
    """
    KPI con fórmula de negocio y query SQL, vinculado a tablas fuente.
    source_table_ids: [uuid, uuid, ...]
    """
    __tablename__ = "kpi_definitions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    category: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    formula: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    sql: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    unit: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    # Lista de UUIDs de DataTable
    source_table_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    project: Mapped["Project"] = relationship("Project")

    def __repr__(self) -> str:
        return f"<KpiDefinition {self.name} project={self.project_id}>"


class GlossaryTerm(Base, TimestampMixin):
    """
    Término del glosario del proyecto. Se inyecta en el prompt de Claude.
    synonyms: ["alias1", "alias2"]
    related_tables: ["tabla1", "tabla2"]
    """
    __tablename__ = "glossary_terms"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True,
        default=uuid.uuid4, server_default=func.gen_random_uuid(),
    )
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False, index=True,
    )
    term: Mapped[str] = mapped_column(String(255), nullable=False)
    definition: Mapped[str] = mapped_column(Text, nullable=False)
    synonyms: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    related_tables: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)

    project: Mapped["Project"] = relationship("Project")

    def __repr__(self) -> str:
        return f"<GlossaryTerm {self.term} project={self.project_id}>"
