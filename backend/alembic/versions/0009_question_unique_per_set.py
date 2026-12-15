"""One row per printed question in a set, so a restart cannot insert it twice.

Revision ID: 0009_question_unique_per_set
Revises: 0008_paper_file_sha256
"""
from alembic import op
import sqlalchemy as sa

revision = "0009_question_unique_per_set"
down_revision = "0008_paper_file_sha256"
branch_labels = None
depends_on = None

NAME = "uq_questions_paper_number_set"


def upgrade():
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    constraints = {c["name"] for c in inspector.get_unique_constraints("questions")}
    indexes = {i["name"] for i in inspector.get_indexes("questions")}
    if NAME in constraints | indexes:
        return
    # Existing duplicates come from a run that was resumed while the first run was still
    # inserting. Keep the lowest row of each group and delete the copies, so the unique
    # index can be built. Options and answers of the deleted copies go with them.
    duplicates = bind.execute(sa.text("""
        SELECT id FROM questions q
        WHERE EXISTS (
            SELECT 1 FROM questions k
            WHERE k.paper_id = q.paper_id
              AND k.question_number = q.question_number
              AND COALESCE(k.paper_set, '') = COALESCE(q.paper_set, '')
              AND k.id < q.id
        )
    """)).fetchall()
    if duplicates:
        ids = [row[0] for row in duplicates]
        bind.execute(sa.text("DELETE FROM options WHERE question_id IN :ids").bindparams(
            sa.bindparam("ids", expanding=True)), {"ids": ids})
        bind.execute(sa.text("DELETE FROM attempt_answers WHERE question_id IN :ids").bindparams(
            sa.bindparam("ids", expanding=True)), {"ids": ids})
        bind.execute(sa.text("DELETE FROM questions WHERE id IN :ids").bindparams(
            sa.bindparam("ids", expanding=True)), {"ids": ids})
    # A unique index rather than a table constraint: SQLite cannot ALTER a table to add a
    # constraint, and the index gives the same guarantee there.
    op.create_index(NAME, "questions", ["paper_id", "question_number", "paper_set"], unique=True)


def downgrade():
    op.drop_index(NAME, table_name="questions")
