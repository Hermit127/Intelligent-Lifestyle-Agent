"""Learning-mode interactive session model."""

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.db.base import Base


class LearningSession(Base):
    """Persisted learning-mode conversation state."""

    __tablename__ = "learning_sessions"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    domain = Column(String(20), nullable=False)
    mode = Column(String(20), nullable=False, default="standard")
    current_stage = Column(String(40), nullable=False, default="requirement_analysis")

    task_payload = Column(Text, nullable=False, default="{}")
    follow_up_points = Column(Text, nullable=False, default="[]")
    confirmed_constraints = Column(Text, nullable=False, default="{}")
    last_validation_result = Column(Text, nullable=False, default="{}")

    planning_snapshot = Column(Text, nullable=False, default="{}")
    reasoning_snapshot = Column(Text, nullable=False, default="{}")

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )

    user = relationship("User", back_populates="learning_sessions")
