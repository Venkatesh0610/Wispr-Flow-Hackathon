import json
from datetime import datetime, timezone
from typing import List, Optional
from database.db import SessionLocal
from database.models import InterviewEvent, InterviewSession, InterviewTurn

class InterviewRepository:
    def __init__(self):
        self.db = SessionLocal()

    def close(self):
        self.db.close()

    def create_or_update_session(
        self,
        session_id: str,
        role: str,
        level: Optional[str] = None,
        language: Optional[str] = None,
        overall_summary: Optional[str] = None,
        years_experience: Optional[float] = None,
        skills: Optional[List[str]] = None,
        max_questions: Optional[int] = None,
        status: Optional[str] = None,
    ) -> InterviewSession:
        sess = self.db.query(InterviewSession).filter(InterviewSession.session_id == session_id).first()
        if not sess:
            sess = InterviewSession(
                session_id=session_id,
                role=role,
                level=level or "Mid-Level",
                language=language or "English",
                overall_summary=overall_summary or "",
                years_experience=years_experience if years_experience is not None else 0,
                skills_json=json.dumps(skills or []),
                max_questions=max_questions if max_questions is not None else 5,
                status=status or "setup",
            )
            self.db.add(sess)
        else:
            sess.role = role
            if level is not None:
                sess.level = level
            if language is not None:
                sess.language = language
            if years_experience is not None:
                sess.years_experience = years_experience
            if skills is not None:
                sess.skills_json = json.dumps(skills)
            if max_questions is not None:
                sess.max_questions = max_questions
            if status is not None:
                sess.status = status
            if overall_summary is not None:
                sess.overall_summary = overall_summary
            sess.updated_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(sess)
        return sess

    def add_turn(
        self,
        session_id: str,
        question_num: int,
        question: str,
        user_answer: str,
        action: str,
        score: float,
        feedback: str,
    ):
        turn = InterviewTurn(
            session_id=session_id,
            question_num=question_num,
            question=question,
            user_answer=user_answer,
            action=action,
            score=score,
            feedback=feedback,
        )
        self.db.add(turn)
        self.db.commit()

    def add_event(
        self,
        session_id: str,
        event_type: str,
        speaker: str,
        content: str,
    ) -> InterviewEvent:
        event = InterviewEvent(
            session_id=session_id,
            event_type=event_type,
            speaker=speaker,
            content=content,
            created_at=datetime.now(timezone.utc),
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def get_events(self, session_id: str) -> List[InterviewEvent]:
        return (
            self.db.query(InterviewEvent)
            .filter(InterviewEvent.session_id == session_id)
            .order_by(InterviewEvent.created_at.asc(), InterviewEvent.event_id.asc())
            .all()
        )

    def get_turns(self, session_id: str) -> List[InterviewTurn]:
        return (
            self.db.query(InterviewTurn)
            .filter(InterviewTurn.session_id == session_id)
            .order_by(InterviewTurn.created_at.asc(), InterviewTurn.turn_id.asc())
            .all()
        )

    def delete_session(self, session_id: str) -> bool:
        session = self.get_session(session_id)
        if not session:
            return False
        self.db.query(InterviewEvent).filter(
            InterviewEvent.session_id == session_id
        ).delete(synchronize_session=False)
        self.db.query(InterviewTurn).filter(
            InterviewTurn.session_id == session_id
        ).delete(synchronize_session=False)
        self.db.delete(session)
        self.db.commit()
        return True

    def get_session(self, session_id: str) -> Optional[InterviewSession]:
        return self.db.query(InterviewSession).filter(InterviewSession.session_id == session_id).first()

    def list_sessions(
        self,
        limit: Optional[int] = None,
    ) -> List[InterviewSession]:
        query = self.db.query(InterviewSession).order_by(
            InterviewSession.updated_at.desc()
        )
        if limit is not None:
            query = query.limit(max(1, limit))
        return query.all()
