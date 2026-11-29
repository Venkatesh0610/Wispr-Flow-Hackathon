import unittest
from datetime import datetime, timezone
from types import SimpleNamespace

from interview_history import (
    format_ist_timestamp,
    group_interview_events,
    group_interview_turns,
)


class InterviewHistoryTests(unittest.TestCase):
    def test_formats_utc_timestamp_as_friendly_ist(self):
        value = datetime(2026, 11, 28, 16, 57, 27, tzinfo=timezone.utc)
        self.assertEqual(
            format_ist_timestamp(value),
            "28th November 2026, 10:27 pm IST",
        )

    def test_uses_correct_ordinal_suffixes(self):
        for day, suffix in ((1, "st"), (2, "nd"), (3, "rd"), (11, "th"), (23, "rd")):
            with self.subTest(day=day):
                value = datetime(2026, 11, day, 0, 0, tzinfo=timezone.utc)
                self.assertIn(f"{day}{suffix} November", format_ist_timestamp(value))

    def test_groups_question_answer_followup_and_feedback(self):
        events = [
            SimpleNamespace(
                event_type="interview_question",
                content="What is RAG?",
                created_at=datetime(2026, 11, 28, 10, 0),
            ),
            SimpleNamespace(
                event_type="candidate_answer",
                content="Retrieval augmented generation.",
                created_at=datetime(2026, 11, 28, 10, 1),
            ),
            SimpleNamespace(
                event_type="followup_question",
                content="Why is retrieval useful?",
                created_at=datetime(2026, 11, 28, 10, 2),
            ),
            SimpleNamespace(
                event_type="candidate_answer",
                content="It adds relevant context.",
                created_at=datetime(2026, 11, 28, 10, 3),
            ),
            SimpleNamespace(
                event_type="evaluation_feedback",
                content="You explained the purpose clearly.",
                created_at=datetime(2026, 11, 28, 10, 4),
            ),
        ]

        groups = group_interview_events(events)

        self.assertEqual(len(groups), 1)
        self.assertEqual(groups[0]["number"], 1)
        self.assertEqual(groups[0]["question"]["content"], "What is RAG?")
        self.assertEqual(
            groups[0]["answer"]["content"],
            "Retrieval augmented generation.",
        )
        self.assertEqual(
            groups[0]["followups"][0]["answer"]["content"],
            "It adds relevant context.",
        )
        self.assertEqual(
            groups[0]["feedback"]["content"],
            "You explained the purpose clearly.",
        )

    def test_groups_legacy_turn_rows_when_event_history_is_missing(self):
        turns = [
            SimpleNamespace(
                question_num=1,
                question="What is RAG?",
                user_answer="A retrieval approach.",
                action="followup",
                feedback="Follow-up probe asked.",
                created_at=datetime(2026, 11, 28, 10, 0),
                turn_id=1,
            ),
            SimpleNamespace(
                question_num=1,
                question="Why retrieve context?",
                user_answer="To ground the answer.",
                action="evaluate",
                feedback="You explained the benefit.",
                created_at=datetime(2026, 11, 28, 10, 2),
                turn_id=2,
            ),
        ]

        groups = group_interview_turns(turns)

        self.assertEqual(groups[0]["question"]["content"], "What is RAG?")
        self.assertEqual(groups[0]["followups"][0]["question"]["content"], "Why retrieve context?")
        self.assertEqual(groups[0]["feedback"]["content"], "You explained the benefit.")


if __name__ == "__main__":
    unittest.main()
