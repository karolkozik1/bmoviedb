"""Add moderated person submissions.

Revision ID: d60a15e21f22
Revises: 8e75a0b9c201
"""
from alembic import op
import sqlalchemy as sa

revision = "d60a15e21f22"
down_revision = "8e75a0b9c201"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "person_submissions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("created_person_id", sa.Integer(), sa.ForeignKey("people.id", ondelete="SET NULL")),
        sa.Column("first_name", sa.String(100), nullable=False),
        sa.Column("last_name", sa.String(100), nullable=False),
        sa.Column("birth_date", sa.Date()),
        sa.Column("death_date", sa.Date()),
        sa.Column("biography", sa.Text()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("rejection_reason", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
    )
    op.create_index("ix_person_submissions_user_id", "person_submissions", ["user_id"])
    op.create_index("ix_person_submissions_status", "person_submissions", ["status"])


def downgrade():
    op.drop_index("ix_person_submissions_status", table_name="person_submissions")
    op.drop_index("ix_person_submissions_user_id", table_name="person_submissions")
    op.drop_table("person_submissions")
