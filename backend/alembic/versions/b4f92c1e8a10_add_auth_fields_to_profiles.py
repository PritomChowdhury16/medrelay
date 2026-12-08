"""add_auth_fields_to_profiles

Revision ID: b4f92c1e8a10
Revises: e9a7b560b785
Create Date: 2026-12-08 06:25:00.000000
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

revision = "b4f92c1e8a10"
down_revision = "e9a7b560b785"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("profiles", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column("auth_provider", sa.String(length=40), nullable=False, server_default="email")
        )
        batch_op.add_column(
            sa.Column("email_verified", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("password_hash", sa.String(length=255), nullable=True)
        )
        batch_op.add_column(
            sa.Column("verification_token_hash", sa.String(length=128), nullable=True)
        )
        batch_op.add_column(
            sa.Column("verification_expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("reset_token_hash", sa.String(length=128), nullable=True)
        )
        batch_op.add_column(
            sa.Column("reset_expires_at", sa.DateTime(timezone=True), nullable=True)
        )
        batch_op.add_column(
            sa.Column("last_sign_in_at", sa.DateTime(timezone=True), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("profiles", schema=None) as batch_op:
        batch_op.drop_column("last_sign_in_at")
        batch_op.drop_column("reset_expires_at")
        batch_op.drop_column("reset_token_hash")
        batch_op.drop_column("verification_expires_at")
        batch_op.drop_column("verification_token_hash")
        batch_op.drop_column("password_hash")
        batch_op.drop_column("email_verified")
        batch_op.drop_column("auth_provider")
