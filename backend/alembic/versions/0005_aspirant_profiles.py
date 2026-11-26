"""Store aspirant preferences and extracted syllabuses."""
from alembic import op
import sqlalchemy as sa

revision = "0005_aspirant_profiles"
down_revision = "0004_question_images"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "aspirant_profiles",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("exam", sa.String(120), nullable=False),
        sa.Column("syllabus_filename", sa.String(255), nullable=True),
        sa.Column("syllabus_text", sa.Text(), nullable=True),
    )


def downgrade():
    op.drop_table("aspirant_profiles")
