import json
import uuid
from datetime import timezone
from typing import Literal
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator, model_validator
from config.settings import settings
from database.db import init_db
from database.repository import InterviewRepository
from llm.model import get_llm
from agent.graph import interview_graph
from interview_profile import InterviewProfile, format_experience

init_db()

app = FastAPI(title=f"{settings.APP_NAME} API", version="0.2.0")

class StartInterviewReq(BaseModel):
    role: str = Field(..., min_length=2, max_length=120, examples=["Software Engineer"])
    level: Literal["Beginner", "Intermediate", "Advanced"] = "Beginner"
    years_experience: float = Field(default=0, ge=0, le=60)
    skills: list[str] = Field(default_factory=list, max_length=20)
    language: Literal["English", "Hindi", "Hinglish"] = "English"
    max_questions: int = Field(default=5, ge=1, le=10)

    @field_validator("role")
    @classmethod
    def clean_role(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter a target role.")
        return value

class AnswerReq(BaseModel):
    session_id: str = Field(..., min_length=1, max_length=80)
    role: str = Field(..., min_length=2, max_length=120)
    level: Literal["Beginner", "Intermediate", "Advanced"] = "Beginner"
    years_experience: float = Field(default=0, ge=0, le=60)
    skills: list[str] = Field(default_factory=list, max_length=20)
    language: Literal["English", "Hindi", "Hinglish"] = "English"
    question_num: int = Field(default=1, ge=1, le=10)
    followup_count: int = Field(default=0, ge=0, le=2)
    max_questions: int = Field(default=5, ge=1, le=10)
    current_question: str = Field(..., min_length=1, max_length=2000)
    user_answer: str = Field(..., max_length=12000)
    force_evaluate: bool = False

    @field_validator("role")
    @classmethod
    def clean_role(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("Enter a target role.")
        return value

    @model_validator(mode="after")
    def validate_question_progress(self):
        if self.question_num > self.max_questions:
            raise ValueError("Question number cannot exceed the interview question count.")
        return self

@app.get("/health")
def health():
    try:
        get_llm().invoke("Hi")
        groq_online = True
    except Exception:
        groq_online = False

    return {
        "status": "ok",
        "groq_online": groq_online,
        "model": settings.GROQ_MODEL
    }

@app.post("/interview/start")
def start_interview(req: StartInterviewReq):
    profile = InterviewProfile(
        role=req.role,
        years_experience=req.years_experience,
        difficulty=req.level,
        max_questions=req.max_questions,
        skills=req.skills,
        language=req.language,
    )
    session_id = f"int_{uuid.uuid4().hex[:10]}"
    res = interview_graph.invoke(
        {
            "session_id": session_id,
            "role": profile.role,
            "level": profile.difficulty,
            "years_experience": profile.years_experience,
            "skills": profile.skills,
            "language": profile.language,
            "question_num": 1,
            "max_questions": profile.max_questions,
            "current_question": "",
            "question_category": "",
            "user_answer": "",
            "action": "ask_question",
            "transcript": [],
            "score": 0,
            "feedback": "",
            "overall_summary": "",
        }
    )
    repository = InterviewRepository()
    try:
        repository.create_or_update_session(
            session_id=session_id,
            role=profile.role,
            level=profile.difficulty,
            language=profile.language,
            years_experience=profile.years_experience,
            skills=profile.skills,
            max_questions=profile.max_questions,
            status="active",
        )
        repository.add_event(
            session_id=session_id,
            event_type="profile_configured",
            speaker="candidate",
            content=(
                f"Role: {profile.role}. Experience: {format_experience(profile.years_experience)}. "
                f"Difficulty: {profile.difficulty}. Questions: {profile.max_questions}. "
                f"Skills: {', '.join(profile.skills) or 'not specified'}. "
                f"Language: {profile.language}."
            ),
        )
        repository.add_event(
            session_id=session_id,
            event_type="interview_question",
            speaker="interviewer",
            content=res["current_question"],
        )
    finally:
        repository.close()
    return {"session_id": session_id, "question": res["current_question"]}

@app.post("/interview/answer")
def submit_answer(req: AnswerReq):
    profile = InterviewProfile(
        role=req.role,
        years_experience=req.years_experience,
        difficulty=req.level,
        max_questions=req.max_questions,
        skills=req.skills,
        language=req.language,
    )
    repository = InterviewRepository()
    try:
        repository.add_event(
            session_id=req.session_id,
            event_type="candidate_answer",
            speaker="candidate",
            content=req.user_answer,
        )
    finally:
        repository.close()

    res = interview_graph.invoke(
        {
            "session_id": req.session_id,
            "role": profile.role,
            "level": profile.difficulty,
            "years_experience": profile.years_experience,
            "skills": profile.skills,
            "language": profile.language,
            "question_num": req.question_num,
            "followup_count": req.followup_count,
            "max_questions": req.max_questions,
            "current_question": req.current_question,
            "question_category": "",
            "user_answer": req.user_answer,
            "action": "evaluate" if req.force_evaluate else "",
            "transcript": [],
            "score": 0,
            "feedback": "",
            "overall_summary": "",
        }
    )
    action = res.get("action")
    if action not in {"followup", "evaluate"}:
        raise RuntimeError(f"Unexpected interview action: {action!r}")

    repository = InterviewRepository()
    try:
        if action == "followup":
            repository.add_event(
                session_id=req.session_id,
                event_type="followup_question",
                speaker="interviewer",
                content=res.get("current_question", ""),
            )
        else:
            repository.add_event(
                session_id=req.session_id,
                event_type="evaluation_feedback",
                speaker="interviewer",
                content=res.get("feedback", ""),
            )
    finally:
        repository.close()

    if action == "followup":
        return {
            "session_id": req.session_id,
            "action": action,
            "followup_count": res.get("followup_count", 0),
            "question_num": req.question_num,
            "next_question": res.get("current_question"),
            "score": None,
            "feedback": "",
            "completed": False,
        }

    completion_warning = ""
    if req.question_num < profile.max_questions:
        next_question_num = req.question_num + 1
        try:
            next_result = interview_graph.invoke(
                {
                    "session_id": req.session_id,
                    "role": profile.role,
                    "level": profile.difficulty,
                    "years_experience": profile.years_experience,
                    "skills": profile.skills,
                    "language": profile.language,
                    "question_num": next_question_num,
                    "max_questions": profile.max_questions,
                    "current_question": "",
                    "question_category": "",
                    "user_answer": "",
                    "action": "ask_question",
                    "transcript": [],
                    "score": 0,
                    "feedback": "",
                    "overall_summary": "",
                }
            )
            next_question = str(next_result.get("current_question", "")).strip()
            if not next_question:
                raise ValueError("The interviewer did not return the next question.")
        except Exception as exc:
            completion_warning = (
                "The answer was evaluated, but the next question could not "
                f"be generated: {exc}"
            )
        else:
            repository = InterviewRepository()
            try:
                repository.add_event(
                    session_id=req.session_id,
                    event_type="interview_question",
                    speaker="interviewer",
                    content=next_question,
                )
            finally:
                repository.close()
            return {
                "session_id": req.session_id,
                "action": action,
                "followup_count": 0,
                "question_num": next_question_num,
                "next_question": next_question,
                "score": res.get("score"),
                "feedback": res.get("feedback", ""),
                "completed": False,
            }

    repository = InterviewRepository()
    try:
        turns = repository.get_turns(req.session_id)
    finally:
        repository.close()
    transcript = [
        {
            "question_num": turn.question_num,
            "question": turn.question,
            "user_answer": turn.user_answer,
            "action": turn.action,
            "score": turn.score,
            "feedback": turn.feedback,
        }
        for turn in turns
    ]
    try:
        summary_result = interview_graph.invoke(
            {
                "session_id": req.session_id,
                "role": profile.role,
                "level": profile.difficulty,
                "years_experience": profile.years_experience,
                "skills": profile.skills,
                "language": profile.language,
                "question_num": req.question_num,
                "max_questions": profile.max_questions,
                "followup_count": 0,
                "max_followups": 1,
                "current_question": "",
                "question_category": "",
                "user_answer": "",
                "action": "summarize",
                "transcript": transcript,
                "score": 0,
                "feedback": "",
                "overall_summary": "",
            }
        )
        summary = str(summary_result.get("overall_summary", "")).strip()
        if not summary:
            raise ValueError("The interviewer did not return a final scorecard.")
    except Exception as exc:
        completion_warning = " ".join(
            part for part in (
                completion_warning,
                f"The final summary could not be generated: {exc}",
            )
            if part
        )
        summary = (
            "### 1. Overall Readiness\n\n"
            "The AI summary could not be generated. Review the individual "
            "scores and feedback below.\n\n"
            "### 2. Top 2 Strengths\n\n"
            "Unavailable because final summary generation failed.\n\n"
            "### 3. Top 2 Areas of Improvement\n\n"
            "Unavailable because final summary generation failed.\n\n"
            "### 4. Recommendations for Improvement\n\n"
            "Review the per-answer feedback for next steps."
        )
    repository = InterviewRepository()
    try:
        repository.add_event(
            session_id=req.session_id,
            event_type="final_summary",
            speaker="interviewer",
            content=summary,
        )
        if completion_warning:
            repository.add_event(
                session_id=req.session_id,
                event_type="system_error",
                speaker="system",
                content=completion_warning,
            )
        repository.create_or_update_session(
            session_id=req.session_id,
            role=profile.role,
            level=profile.difficulty,
            language=profile.language,
            years_experience=profile.years_experience,
            skills=profile.skills,
            max_questions=profile.max_questions,
            status="completed",
            overall_summary=summary,
        )
    finally:
        repository.close()

    return {
        "session_id": req.session_id,
        "action": action,
        "followup_count": 0,
        "question_num": req.question_num,
        "next_question": None,
        "score": res.get("score"),
        "feedback": res.get("feedback", ""),
        "overall_summary": summary,
        "completed": True,
        "warning": completion_warning or None,
    }

@app.get("/interview/{session_id}")
def get_interview(session_id: str):
    repo = InterviewRepository()
    try:
        sess = repo.get_session(session_id)
        if not sess:
            raise HTTPException(status_code=404, detail="Session not found")
        turns = repo.get_turns(session_id)
        events = repo.get_events(session_id)
    finally:
        repo.close()
    try:
        skills = json.loads(sess.skills_json or "[]")
    except json.JSONDecodeError:
        skills = []
    if not isinstance(skills, list):
        skills = []
    return {
        "session_id": sess.session_id,
        "role": sess.role,
        "level": sess.level,
        "language": sess.language,
        "years_experience": sess.years_experience,
        "skills": skills,
        "max_questions": sess.max_questions,
        "status": sess.status,
        "overall_summary": sess.overall_summary,
        "turns": [
            {
                "question_num": t.question_num,
                "question": t.question,
                "user_answer": t.user_answer,
                "action": t.action,
                "score": t.score,
                "feedback": t.feedback,
            }
            for t in turns
        ],
        "events": [
            {
                "event_type": event.event_type,
                "speaker": event.speaker,
                "content": event.content,
                "created_at": (
                    event.created_at.replace(tzinfo=timezone.utc)
                    if event.created_at.tzinfo is None
                    else event.created_at
                ).isoformat(),
            }
            for event in events
        ],
    }
