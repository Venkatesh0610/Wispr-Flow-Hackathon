from datetime import datetime, timedelta, timezone
from typing import Any


IST = timezone(timedelta(hours=5, minutes=30), name="IST")
INTERVIEW_EVENT_TYPES = {
    "interview_question",
    "candidate_answer",
    "followup_question",
    "evaluation_feedback",
    "question_repeated",
    "repeat_request",
}


def format_ist_timestamp(value: datetime | None) -> str:
    if value is None:
        return "Time unavailable"
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    local_time = value.astimezone(IST)
    day = local_time.day
    if 11 <= day % 100 <= 13:
        suffix = "th"
    else:
        suffix = {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    hour = local_time.strftime("%I").lstrip("0") or "12"
    return (
        f"{day}{suffix} {local_time.strftime('%B %Y')}, "
        f"{hour}:{local_time.strftime('%M')} "
        f"{local_time.strftime('%p').lower()} IST"
    )


def group_interview_events(events: list[Any]) -> list[dict[str, Any]]:
    groups: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    awaiting_followup_answer = False

    for event in events:
        event_type = event.event_type
        item = {
            "content": event.content,
            "created_at": event.created_at,
        }

        if event_type == "interview_question":
            current = {
                "number": len(groups) + 1,
                "question": item,
                "answer": None,
                "followups": [],
                "feedback": None,
                "repeats": [],
                "repeat_requests": [],
            }
            groups.append(current)
            awaiting_followup_answer = False
        elif current is None:
            continue
        elif event_type == "followup_question":
            current["followups"].append(
                {"question": item, "answer": None}
            )
            awaiting_followup_answer = True
        elif event_type == "candidate_answer":
            if awaiting_followup_answer and current["followups"]:
                current["followups"][-1]["answer"] = item
                awaiting_followup_answer = False
            elif current["answer"] is None:
                current["answer"] = item
        elif event_type == "evaluation_feedback":
            current["feedback"] = item
        elif event_type == "question_repeated":
            current["repeats"].append(item)
        elif event_type == "repeat_request":
            current["repeat_requests"].append(item)

    return groups


def group_interview_turns(turns: list[Any]) -> list[dict[str, Any]]:
    """Provide question-led history for legacy sessions without event logs."""
    grouped: dict[int, list[Any]] = {}
    for turn in turns:
        grouped.setdefault(turn.question_num, []).append(turn)

    groups = []
    for number, question_turns in sorted(grouped.items()):
        question_turns.sort(
            key=lambda turn: (turn.created_at, turn.turn_id)
        )
        first = question_turns[0]
        group = {
            "number": number,
            "question": {
                "content": first.question,
                "created_at": first.created_at,
            },
            "answer": {
                "content": first.user_answer,
                "created_at": first.created_at,
            },
            "followups": [],
            "feedback": None,
            "repeats": [],
            "repeat_requests": [],
        }
        for turn in question_turns[1:]:
            group["followups"].append(
                {
                    "question": {
                        "content": turn.question,
                        "created_at": turn.created_at,
                    },
                    "answer": {
                        "content": turn.user_answer,
                        "created_at": turn.created_at,
                    },
                }
            )
        evaluated_turns = [
            turn for turn in question_turns if turn.action == "evaluate"
        ]
        if evaluated_turns:
            final_turn = evaluated_turns[-1]
            group["feedback"] = {
                "content": final_turn.feedback,
                "created_at": final_turn.created_at,
            }
        groups.append(group)
    return groups
