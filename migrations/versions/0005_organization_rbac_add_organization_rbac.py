"""Add organization RBAC.

Revision ID: 0005_organization_rbac
Revises: 0004_google_oidc
Create Date: 2026-12-12 05:01:59.192976
"""

from collections.abc import Sequence

import sqlalchemy as sa
import sqlmodel
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_organization_rbac"
down_revision: str | None = "0004_google_oidc"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization_id", sa.Integer(), nullable=True),
        sa.Column(
            "scope_id",
            sa.Integer(),
            sa.Computed("COALESCE(organization_id, 0)", persisted=True),
            nullable=False,
        ),
        sa.Column("name", sqlmodel.sql.sqltypes.AutoString(length=80), nullable=False),
        sa.Column(
            "permissions", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.CheckConstraint(
            "organization_id IS NULL OR organization_id > 0",
            name=op.f("ck_roles_positive_organization_scope"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_roles_organization_id_organizations"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("scope_id", "id", name="uq_roles_scope_id_id"),
        sa.UniqueConstraint("scope_id", "name", name="uq_roles_scope_id_name"),
    )
    op.create_index(
        op.f("ix_roles_organization_id"),
        "roles",
        ["organization_id"],
        unique=False,
    )

    op.add_column("users", sa.Column("role_scope_id", sa.Integer(), nullable=True))
    op.add_column("users", sa.Column("role_id", sa.Integer(), nullable=True))
    op.create_check_constraint(
        op.f("ck_users_valid_role_scope"),
        "users",
        "(role_scope_id IS NULL AND role_id IS NULL) OR "
        "(role_scope_id IS NOT NULL AND role_id IS NOT NULL "
        "AND role_scope_id IN (0, organization_id))",
    )
    op.create_check_constraint(
        op.f("ck_users_owner_has_no_assigned_role"),
        "users",
        "NOT is_owner OR (role_scope_id IS NULL AND role_id IS NULL)",
    )
    op.create_foreign_key(
        "fk_users_role_scope_role_id",
        "users",
        "roles",
        ["role_scope_id", "role_id"],
        ["scope_id", "id"],
    )


def downgrade() -> None:
    op.drop_constraint("fk_users_role_scope_role_id", "users", type_="foreignkey")
    op.drop_constraint(
        op.f("ck_users_owner_has_no_assigned_role"), "users", type_="check"
    )
    op.drop_constraint(op.f("ck_users_valid_role_scope"), "users", type_="check")
    op.drop_column("users", "role_id")
    op.drop_column("users", "role_scope_id")
    op.drop_index(op.f("ix_roles_organization_id"), table_name="roles")
    op.drop_table("roles")
