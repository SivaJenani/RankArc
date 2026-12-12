"""Store a per-owner file hash so the same paper cannot be uploaded twice.

Revision ID: 0008_paper_file_sha256
Revises: 0007_paper_files
"""
from alembic import op
import sqlalchemy as sa

revision = "0008_paper_file_sha256"
down_revision = "0007_paper_files"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    columns = {column["name"] for column in inspector.get_columns("papers")}
    if "file_sha256" not in columns:
        op.add_column("papers", sa.Column("file_sha256", sa.String(length=64), nullable=True))
        op.create_index("ix_papers_file_sha256", "papers", ["file_sha256"])
    constraints = {c["name"] for c in inspector.get_unique_constraints("papers")}
    indexes = {i["name"] for i in inspector.get_indexes("papers")}
    if "uq_papers_owner_file_sha256" not in constraints | indexes:
        # A unique index rather than a table constraint: SQLite cannot ALTER a table to add a
        # constraint, and the index gives the same one-row-per-owner-and-file guarantee there.
        op.create_index(
            "uq_papers_owner_file_sha256",
            "papers",
            ["owner_id", "file_sha256"],
            unique=True,
        )


def downgrade():
    op.drop_index("uq_papers_owner_file_sha256", table_name="papers")
    op.drop_index("ix_papers_file_sha256", table_name="papers")
    op.drop_column("papers", "file_sha256")
