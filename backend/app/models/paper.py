from enum import StrEnum

from sqlalchemy import ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class PaperStatus(StrEnum):
    uploading = "uploading"
    processing = "processing"
    needs_review = "needs_review"
    ready = "ready"
    failed = "failed"
    archived = "archived"


class Paper(TimestampMixin, Base):
    __tablename__ = "papers"
    __table_args__ = (
        # One owner cannot hold the same original twice. NULL (older papers, or an upload we could
        # not hash) never conflicts, so rows uploaded before this column stay outside detection.
        UniqueConstraint("owner_id", "file_sha256", name="uq_papers_owner_file_sha256"),
    )
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    exam_id: Mapped[int | None] = mapped_column(ForeignKey("exams.id"), index=True, nullable=True)
    year: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    status: Mapped[str] = mapped_column(String(20), default=PaperStatus.uploading)
    file_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    answer_key_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    filename: Mapped[str | None] = mapped_column(String(260), nullable=True)
    file_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # sha256 of the uploaded original, compared per owner to refuse a second copy of the same paper.
    file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    # JSON blob: exam metadata detected from document (title, categories, sets, duration_minutes)
    meta: Mapped[str | None] = mapped_column(Text, nullable=True)

    exam = relationship("Exam", back_populates="papers", foreign_keys=[exam_id])
    questions: Mapped[list["Question"]] = relationship("Question", back_populates="paper", lazy="select")
    attempts: Mapped[list["Attempt"]] = relationship("Attempt", back_populates="paper", lazy="select")
