"""Persist the access level granted by an invitation."""

import sqlalchemy as sa
from alembic import op

revision = "0007_invitation_owner"
down_revision = "0006_access_audit"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "invitations",
        sa.Column("is_owner", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("invitations", "is_owner")
