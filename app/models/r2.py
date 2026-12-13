import uuid
from datetime import datetime
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, Text, func, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class TargetRole(Base):
    __tablename__ = "target_roles"
    __table_args__ = (Index("ix_target_roles_user_active", "user_id", "is_active"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    seniority: Mapped[str | None] = mapped_column(String(80))
    location: Mapped[str | None] = mapped_column(String(160))
    work_mode: Mapped[str | None] = mapped_column(String(40))
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class RoleSource(Base):
    __tablename__ = "role_sources"
    __table_args__ = (Index("ix_role_sources_role_created", "target_role_id", "created_at"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("target_roles.id", ondelete="CASCADE"), nullable=False)
    source_label: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(1000))
    source_text: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class RoleRequirement(Base):
    __tablename__ = "role_requirements"
    __table_args__ = (Index("ix_role_requirements_source", "source_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("role_sources.id", ondelete="CASCADE"), nullable=False)
    requirement_text: Mapped[str] = mapped_column(Text, nullable=False)
    normalized_skill: Mapped[str | None] = mapped_column(String(120))
    importance: Mapped[str] = mapped_column(String(20), nullable=False, server_default="required")
    source_position: Mapped[int] = mapped_column(Integer, nullable=False)


class GapAssessment(Base):
    __tablename__ = "gap_assessments"
    __table_args__ = (Index("ix_gap_assessments_user_created", "user_id", "created_at"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    target_role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("target_roles.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("role_sources.id", ondelete="CASCADE"), nullable=False)
    source_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    profile_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    scoring_version: Mapped[str] = mapped_column(String(40), nullable=False)
    overall_score: Mapped[float | None] = mapped_column(Numeric(5, 2))
    known_requirement_count: Mapped[int] = mapped_column(Integer, nullable=False)
    unknown_requirement_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class RequirementMatch(Base):
    __tablename__ = "requirement_matches"
    __table_args__ = (Index("ix_requirement_matches_assessment", "assessment_id"),)
    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    assessment_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("gap_assessments.id", ondelete="CASCADE"), nullable=False)
    requirement_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("role_requirements.id", ondelete="CASCADE"), nullable=False)
    classification: Mapped[str] = mapped_column(String(20), nullable=False)
    score: Mapped[float] = mapped_column(Numeric(4, 3), nullable=False)
    matched_user_skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("user_skills.id", ondelete="SET NULL"))
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
