from sqlalchemy import Integer, LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class QuestionAsset(Base):
    """Question images kept in the database so they survive redeploys."""
    __tablename__ = "question_assets"

    filename: Mapped[str] = mapped_column(String(120), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)


class PaperFile(Base):
    """The original upload, kept until processing ends so a restart can resume it."""
    __tablename__ = "paper_files"

    paper_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
