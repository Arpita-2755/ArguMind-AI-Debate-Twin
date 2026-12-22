from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from db.base import Base


class DebateModel(Base):
    """
    One debate. Queryable facts are columns; the whole DebateState
    (plan, turns, evidence, fact checks, judge result, analysis) is a
    JSONB snapshot written after every step.
    """

    __tablename__ = "debates"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    topic: Mapped[str] = mapped_column(Text, nullable=False)

    user_stance: Mapped[str] = mapped_column(String(100), nullable=False)

    ai_stance: Mapped[str] = mapped_column(String(100), nullable=False)

    # See app.debate_status.DebateStatus.
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)

    # Human-readable progress of the running job, e.g. "Fact-checking".
    stage: Mapped[str | None] = mapped_column(String(100), nullable=True)

    error: Mapped[str | None] = mapped_column(Text, nullable=True)

    current_round: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    total_rounds: Mapped[int] = mapped_column(Integer, nullable=False)

    winner: Mapped[str | None] = mapped_column(String(30), nullable=True)

    state_json: Mapped[dict | None] = mapped_column(JSONB, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    updated_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
