"""Keep question images in the database so a redeploy does not lose them."""
from alembic import op
import sqlalchemy as sa

revision = "0006_question_assets"
down_revision = "0005_aspirant_profiles"
branch_labels = None
depends_on = None


def upgrade():
    inspector = sa.inspect(op.get_bind())
    if "question_assets" in inspector.get_table_names():
        return
    op.create_table(
        "question_assets",
        sa.Column("filename", sa.String(120), primary_key=True),
        sa.Column("content", sa.LargeBinary(), nullable=False),
    )


def downgrade():
    op.drop_table("question_assets")
