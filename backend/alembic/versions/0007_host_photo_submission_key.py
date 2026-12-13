"""Deduplicate retries of the same host photo upload."""
from alembic import op
import sqlalchemy as sa

revision = "0007"
down_revision = "0006"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("host_photo", sa.Column("submission_key", sa.String(64), nullable=True))
    op.create_unique_constraint("uq_host_photo_submission_key", "host_photo", ["submission_key"])


def downgrade():
    op.drop_constraint("uq_host_photo_submission_key", "host_photo", type_="unique")
    op.drop_column("host_photo", "submission_key")
