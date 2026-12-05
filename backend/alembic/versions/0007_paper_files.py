"""Keep the original upload until processing finishes, so a restart can resume it."""
from alembic import op
import sqlalchemy as sa

revision = "0007_paper_files"
down_revision = "0006_question_assets"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "paper_files" in inspector.get_table_names():
        return
    op.create_table(
        "paper_files",
        sa.Column("paper_id", sa.Integer(), primary_key=True),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )


def downgrade():
    op.drop_table("paper_files")
