from typing import TypedDict, List

class InterviewState(TypedDict):
    session_id: str
    role: str
    level: str
    years_experience: float
    skills: List[str]
    language: str
    question_num: int
    max_questions: int
    followup_count: int
    max_followups: int
    current_question: str
    question_category: str
    user_answer: str
    action: str
    transcript: List[dict]
    score: float
    feedback: str
    overall_summary: str