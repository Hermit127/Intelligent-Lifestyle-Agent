"""Structured preference memory models."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class PreferenceMemory(Base):
    """Container for one user's structured preference memory."""

    __tablename__ = "preference_memories"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    name = Column(String(50), nullable=False, default="default")
    summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )

    user = relationship("User", back_populates="preference_memories")
    facts = relationship("PreferenceFact", back_populates="memory")
    update_logs = relationship("PreferenceUpdateLog", back_populates="memory")


class PreferenceFact(Base):
    """One structured preference fact."""

    __tablename__ = "preference_facts"

    id = Column(Integer, primary_key=True, index=True)
    memory_id = Column(Integer, ForeignKey("preference_memories.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)

    namespace = Column(String(50), nullable=False, index=True)
    key = Column(String(100), nullable=False, index=True)
    value_json = Column(Text, nullable=False)
    normalized_value = Column(String(255), nullable=False, index=True)
    value_type = Column(String(30), nullable=False, default="string")

    source_type = Column(String(50), nullable=False, default="explicit_user")
    source_domain = Column(String(50), nullable=True)
    confidence = Column(Float, nullable=False, default=1.0)
    priority = Column(Integer, nullable=False, default=50)
    is_hard_constraint = Column(Boolean, nullable=False, default=False)
    allow_multiple = Column(Boolean, nullable=False, default=True)
    effective_from = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    effective_until = Column(DateTime, nullable=True)
    is_active = Column(Boolean, nullable=False, default=True)
    summary_text = Column(Text, nullable=False, default="")

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
        onupdate=lambda: datetime.now(timezone.utc).replace(tzinfo=None),
    )

    memory = relationship("PreferenceMemory", back_populates="facts")
    user = relationship("User", back_populates="preference_facts")
    update_logs = relationship("PreferenceUpdateLog", back_populates="fact")


class PreferenceUpdateLog(Base):
    """History of preference merge decisions."""

    __tablename__ = "preference_update_logs"

    id = Column(Integer, primary_key=True, index=True)
    memory_id = Column(Integer, ForeignKey("preference_memories.id"), index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), index=True, nullable=False)
    fact_id = Column(Integer, ForeignKey("preference_facts.id"), nullable=True)

    namespace = Column(String(50), nullable=False)
    key = Column(String(100), nullable=False)
    merge_action = Column(String(20), nullable=False)
    conflict_detected = Column(Boolean, nullable=False, default=False)
    previous_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    reason = Column(Text, nullable=False)
    source_type = Column(String(50), nullable=False, default="explicit_user")

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc).replace(tzinfo=None))

    memory = relationship("PreferenceMemory", back_populates="update_logs")
    fact = relationship("PreferenceFact", back_populates="update_logs")
    user = relationship("User", back_populates="preference_update_logs")
