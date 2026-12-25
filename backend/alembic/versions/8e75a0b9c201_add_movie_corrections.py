"""Add moderated movie correction proposals.

Revision ID: 8e75a0b9c201
Revises: 57430ce21ecd
"""
from alembic import op
import sqlalchemy as sa

revision = "8e75a0b9c201"
down_revision = "57430ce21ecd"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "movie_corrections",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("movie_id", sa.Integer(), sa.ForeignKey("movies.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reviewer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("proposed_changes", sa.JSON(), nullable=False),
        sa.Column("original_values", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_movie_corrections_movie_id", "movie_corrections", ["movie_id"])
    op.create_index("ix_movie_corrections_user_id", "movie_corrections", ["user_id"])
    op.create_index("ix_movie_corrections_status", "movie_corrections", ["status"])


def downgrade():
    op.drop_index("ix_movie_corrections_status", table_name="movie_corrections")
    op.drop_index("ix_movie_corrections_user_id", table_name="movie_corrections")
    op.drop_index("ix_movie_corrections_movie_id", table_name="movie_corrections")
    op.drop_table("movie_corrections")
