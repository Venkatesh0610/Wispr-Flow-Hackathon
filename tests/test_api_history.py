import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

import api.main as api


class ApiHistoryTests(unittest.TestCase):
    def test_api_profile_accepts_fractional_years(self):
        start = api.StartInterviewReq(
            role="AI Engineer",
            years_experience=0.5,
            level="Beginner",
        )
        answer = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=0.5,
            current_question="What is RAG?",
            user_answer="A retrieval approach.",
        )
        self.assertEqual(start.years_experience, 0.5)
        self.assertEqual(answer.years_experience, 0.5)

    def test_history_returns_profile_turns_and_utc_event_timestamps(self):
        session = SimpleNamespace(
            session_id="session-1",
            role="AI Engineer",
            level="Beginner",
            language="English",
            years_experience=2,
            skills_json='["RAG"]',
            max_questions=5,
            status="completed",
            overall_summary="Summary",
        )
        event = SimpleNamespace(
            event_type="candidate_answer",
            speaker="candidate",
            content="My answer",
            created_at=datetime(2026, 1, 1, 12, 0, 0),
        )
        turn = SimpleNamespace(
            question_num=1,
            question="Question",
            user_answer="My answer",
            action="evaluate",
            score=8.5,
            feedback="Feedback",
        )
        repository = SimpleNamespace(
            get_session=lambda session_id: session,
            get_turns=lambda session_id: [turn],
            get_events=lambda session_id: [event],
            close=lambda: None,
        )
        with patch.object(api, "InterviewRepository", return_value=repository):
            result = api.get_interview("session-1")

        self.assertEqual(result["skills"], ["RAG"])
        self.assertEqual(result["turns"][0]["score"], 8.5)
        self.assertEqual(
            result["events"][0]["created_at"],
            "2026-01-01T12:00:00+00:00",
        )

    def test_followup_response_preserves_question_number_and_count(self):
        candidate_repository = Mock()
        response_repository = Mock()
        request = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=2,
            level="Beginner",
            skills=["RAG"],
            question_num=1,
            max_questions=2,
            current_question="How would you evaluate a RAG pipeline?",
            user_answer="I would compare retrieval and answer quality.",
        )
        with (
            patch.object(
                api,
                "InterviewRepository",
                side_effect=[candidate_repository, response_repository],
            ),
            patch.object(
                api.interview_graph,
                "invoke",
                return_value={
                    "action": "followup",
                    "current_question": "How would you measure retrieval quality?",
                    "followup_count": 1,
                },
            ),
        ):
            result = api.submit_answer(request)

        self.assertEqual(result["action"], "followup")
        self.assertEqual(result["followup_count"], 1)
        self.assertEqual(result["question_num"], 1)
        self.assertEqual(
            result["next_question"],
            "How would you measure retrieval quality?",
        )
        self.assertEqual(
            candidate_repository.add_event.call_args.kwargs["event_type"],
            "candidate_answer",
        )

    def test_evaluated_answer_advances_to_the_next_question(self):
        repositories = [Mock(), Mock(), Mock()]
        request = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=2,
            level="Beginner",
            skills=["RAG"],
            question_num=1,
            max_questions=2,
            current_question="Question one?",
            user_answer="An answer.",
        )
        with (
            patch.object(api, "InterviewRepository", side_effect=repositories),
            patch.object(
                api.interview_graph,
                "invoke",
                side_effect=[
                    {"action": "evaluate", "score": 7.0, "feedback": "Feedback"},
                    {"current_question": "Question two?"},
                ],
            ),
        ):
            result = api.submit_answer(request)

        self.assertEqual(result["action"], "evaluate")
        self.assertEqual(result["question_num"], 2)
        self.assertEqual(result["next_question"], "Question two?")
        self.assertFalse(result["completed"])

    def test_final_answer_generates_summary_and_completes_session(self):
        candidate_repository = Mock()
        evaluation_repository = Mock()
        turns_repository = Mock()
        turns_repository.get_turns.return_value = [
            SimpleNamespace(
                question_num=1,
                question="Question one?",
                user_answer="An answer.",
                action="evaluate",
                score=7.0,
                feedback="Feedback",
            )
        ]
        summary_repository = Mock()
        request = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=2,
            level="Beginner",
            skills=["RAG"],
            question_num=1,
            max_questions=1,
            current_question="Question one?",
            user_answer="An answer.",
        )
        with (
            patch.object(
                api,
                "InterviewRepository",
                side_effect=[
                    candidate_repository,
                    evaluation_repository,
                    turns_repository,
                    summary_repository,
                ],
            ),
            patch.object(
                api.interview_graph,
                "invoke",
                side_effect=[
                    {"action": "evaluate", "score": 7.0, "feedback": "Feedback"},
                    {"overall_summary": "Final scorecard"},
                ],
            ) as invoke,
        ):
            result = api.submit_answer(request)

        self.assertTrue(result["completed"])
        self.assertEqual(result["overall_summary"], "Final scorecard")
        self.assertEqual(
            invoke.call_args_list[1].args[0]["transcript"][0]["action"],
            "evaluate",
        )
        self.assertEqual(
            summary_repository.create_or_update_session.call_args.kwargs["status"],
            "completed",
        )

    def test_next_question_failure_finishes_with_a_warning_not_a_retried_answer(self):
        repositories = [Mock(), Mock(), Mock(), Mock()]
        repositories[2].get_turns.return_value = []
        request = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=2,
            level="Beginner",
            skills=["RAG"],
            question_num=1,
            max_questions=2,
            current_question="Question one?",
            user_answer="An answer.",
        )
        with (
            patch.object(api, "InterviewRepository", side_effect=repositories),
            patch.object(
                api.interview_graph,
                "invoke",
                side_effect=[
                    {"action": "evaluate", "score": 7.0, "feedback": "Feedback"},
                    RuntimeError("model unavailable"),
                    {"overall_summary": "Partial scorecard"},
                ],
            ),
        ):
            result = api.submit_answer(request)

        self.assertTrue(result["completed"])
        self.assertEqual(result["overall_summary"], "Partial scorecard")
        self.assertIn("next question could not be generated", result["warning"])
        self.assertEqual(
            repositories[3].create_or_update_session.call_args.kwargs["status"],
            "completed",
        )

    def test_summary_failure_returns_a_transparent_fallback(self):
        repositories = [Mock(), Mock(), Mock(), Mock()]
        repositories[2].get_turns.return_value = []
        request = api.AnswerReq(
            session_id="session-1",
            role="AI Engineer",
            years_experience=2,
            level="Beginner",
            skills=["RAG"],
            question_num=1,
            max_questions=1,
            current_question="Question one?",
            user_answer="An answer.",
        )
        with (
            patch.object(api, "InterviewRepository", side_effect=repositories),
            patch.object(
                api.interview_graph,
                "invoke",
                side_effect=[
                    {"action": "evaluate", "score": 7.0, "feedback": "Feedback"},
                    RuntimeError("summary unavailable"),
                ],
            ),
        ):
            result = api.submit_answer(request)

        self.assertTrue(result["completed"])
        self.assertIn("summary could not be generated", result["warning"])
        self.assertIn("could not be generated", result["overall_summary"])


if __name__ == "__main__":
    unittest.main()
