from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class AspirantProfile(Base):
    __tablename__ = "aspirant_profiles"

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    exam: Mapped[str] = mapped_column(String(120))
    syllabus_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    syllabus_text: Mapped[str | None] = mapped_column(Text, nullable=True)
