from sqlalchemy import LargeBinary, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class QuestionAsset(Base):
    """Question images kept in the database so they survive redeploys."""
    __tablename__ = "question_assets"

    filename: Mapped[str] = mapped_column(String(120), primary_key=True)
    content: Mapped[bytes] = mapped_column(LargeBinary)
