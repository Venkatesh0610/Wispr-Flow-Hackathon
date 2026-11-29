from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, Integer, Float, DateTime, ForeignKey
from database.db import Base

def utcnow():
    return datetime.now(timezone.utc)

class InterviewSession(Base):
    __tablename__ = "interview_sessions"
    session_id = Column(String, primary_key=True)
    role = Column(String, nullable=False)
    level = Column(String, default="Mid-Level")
    language = Column(String, default="English")
    years_experience = Column(Float, nullable=False, default=0)
    skills_json = Column(Text, nullable=False, default="[]")
    max_questions = Column(Integer, nullable=False, default=5)
    status = Column(String, nullable=False, default="setup")
    overall_summary = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow)

class InterviewTurn(Base):
    __tablename__ = "interview_turns"
    turn_id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String, ForeignKey("interview_sessions.session_id"), index=True)
    question_num = Column(Integer, default=1)
    question = Column(Text, nullable=False)
    user_answer = Column(Text, nullable=False)
    action = Column(String, default="evaluate")
    score = Column(Float, default=0)
    feedback = Column(Text, default="")
    created_at = Column(DateTime, default=utcnow)


class InterviewEvent(Base):
    __tablename__ = "interview_events"
    event_id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(
        String,
        ForeignKey("interview_sessions.session_id"),
        nullable=False,
        index=True,
    )
    event_type = Column(String, nullable=False)
    speaker = Column(String, nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
