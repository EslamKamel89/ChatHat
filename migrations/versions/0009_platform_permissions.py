"""Move staff access to direct platform permission assignments."""

import sqlalchemy as sa
from alembic import op

revision = "0009_platform_permissions"
down_revision = "0008_staff_access"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "platform_permissions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("code", sa.String(128), nullable=False, unique=True),
    )
    op.create_table(
        "platform_operator_permissions",
        sa.Column(
            "operator_id",
            sa.Integer,
            sa.ForeignKey("platform_operators.id"),
            primary_key=True,
        ),
        sa.Column(
            "permission_id",
            sa.Integer,
            sa.ForeignKey("platform_permissions.id"),
            primary_key=True,
        ),
    )
    op.add_column(
        "staff_events", sa.Column("permission_code", sa.String(128), nullable=True)
    )
    # Freeze the original catalog here so later enum additions do not change history.
    op.execute(
        "INSERT INTO platform_permissions (code) VALUES ('staff.access'), ('directory.view')"
    )
    op.execute(
        """
        INSERT INTO platform_operator_permissions (operator_id, permission_id)
        SELECT o.id, p.id
        FROM platform_operators o CROSS JOIN platform_permissions p
        WHERE o.can_access_staff AND NOT o.disabled AND p.code = 'staff.access'
    """
    )
    op.drop_column("platform_operators", "can_access_staff")


def downgrade() -> None:
    op.add_column("platform_operators", sa.Column("can_access_staff", sa.Boolean))
    op.execute(
        """
        UPDATE platform_operators o SET can_access_staff = EXISTS (
            SELECT 1 FROM platform_operator_permissions a
            JOIN platform_permissions p ON p.id = a.permission_id
            WHERE a.operator_id = o.id AND p.code = 'staff.access'
        )
    """
    )
    op.alter_column("platform_operators", "can_access_staff", nullable=False)
    op.drop_column("staff_events", "permission_code")
    op.drop_table("platform_operator_permissions")
    op.drop_table("platform_permissions")
