"""Create R2 target-role and career-gap intelligence tables.

Revision ID: 0004_r2_target_role_gap
Revises: 0003_r1_schema_reconciliation
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0004_r2_target_role_gap"
down_revision = "0003_r1_schema_reconciliation"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "target_roles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("seniority", sa.String(80)),
        sa.Column("location", sa.String(160)),
        sa.Column("work_mode", sa.String(40)),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_target_roles_user_active", "target_roles", ["user_id", "is_active"])
    op.create_table(
        "role_sources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("target_roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_label", sa.String(200)),
        sa.Column("source_url", sa.String(1000)),
        sa.Column("source_text", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_role_sources_role_created", "role_sources", ["target_role_id", "created_at"])
    op.create_table(
        "role_requirements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("role_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requirement_text", sa.Text(), nullable=False),
        sa.Column("normalized_skill", sa.String(120)),
        sa.Column("importance", sa.String(20), nullable=False, server_default="required"),
        sa.Column("source_position", sa.Integer(), nullable=False),
    )
    op.create_index("ix_role_requirements_source", "role_requirements", ["source_id"])
    op.create_table(
        "gap_assessments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("target_role_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("target_roles.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("role_sources.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source_content_hash", sa.String(64), nullable=False),
        sa.Column("profile_snapshot_hash", sa.String(64), nullable=False),
        sa.Column("scoring_version", sa.String(40), nullable=False),
        sa.Column("overall_score", sa.Numeric(5, 2)),
        sa.Column("known_requirement_count", sa.Integer(), nullable=False),
        sa.Column("unknown_requirement_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_gap_assessments_user_created", "gap_assessments", ["user_id", "created_at"])
    op.create_table(
        "requirement_matches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("assessment_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("gap_assessments.id", ondelete="CASCADE"), nullable=False),
        sa.Column("requirement_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("role_requirements.id", ondelete="CASCADE"), nullable=False),
        sa.Column("classification", sa.String(20), nullable=False),
        sa.Column("score", sa.Numeric(4, 3), nullable=False),
        sa.Column("matched_user_skill_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("user_skills.id", ondelete="SET NULL")),
        sa.Column("rationale", sa.Text(), nullable=False),
    )
    op.create_index("ix_requirement_matches_assessment", "requirement_matches", ["assessment_id"])


def downgrade():
    op.drop_index("ix_requirement_matches_assessment", table_name="requirement_matches")
    op.drop_table("requirement_matches")
    op.drop_index("ix_gap_assessments_user_created", table_name="gap_assessments")
    op.drop_table("gap_assessments")
    op.drop_index("ix_role_requirements_source", table_name="role_requirements")
    op.drop_table("role_requirements")
    op.drop_index("ix_role_sources_role_created", table_name="role_sources")
    op.drop_table("role_sources")
    op.drop_index("ix_target_roles_user_active", table_name="target_roles")
    op.drop_table("target_roles")
