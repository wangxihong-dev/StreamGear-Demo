"""Deduplicate retried no-code registrations without merging distinct devices."""
from alembic import op
import sqlalchemy as sa

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("device_record", sa.Column("submission_key", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_device_record_submission_key", "device_record", ["submission_key"])


def downgrade():
    op.drop_constraint("uq_device_record_submission_key", "device_record", type_="unique")
    op.drop_column("device_record", "submission_key")
