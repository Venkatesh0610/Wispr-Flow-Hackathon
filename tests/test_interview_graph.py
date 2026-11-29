import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import agent.graph as graph


def interview_state(**overrides):
    state = {
        "session_id": "test-session",
        "role": "AI Engineer",
        "level": "Beginner",
        "years_experience": 2,
        "skills": ["RAG", "guardrails"],
        "language": "English",
        "question_num": 1,
        "max_questions": 5,
        "followup_count": 0,
        "max_followups": 1,
        "current_question": "How would you evaluate a RAG pipeline?",
        "question_category": "RAG",
        "user_answer": "I would compare retrieval and answer quality.",
        "action": "",
        "transcript": [],
        "score": 0,
        "feedback": "",
        "overall_summary": "",
    }
    state.update(overrides)
    return state


class InterviewGraphTests(unittest.TestCase):
    def test_followup_decision_uses_profile_and_does_not_require_long_answers(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(content="EVALUATE")
        with patch.object(graph, "get_llm", return_value=llm) as get_llm:
            result = graph.decide_action_node(interview_state())

        self.assertEqual(result["action"], "evaluate")
        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertIn("2 years", prompt)
        self.assertIn("RAG, guardrails", prompt)
        self.assertIn("follow up merely because an answer is brief", prompt)

    def test_generated_question_prompt_includes_personalization(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(
            content="How would you evaluate retrieval quality in a RAG system?"
        )
        with patch.object(graph, "get_llm", return_value=llm) as get_llm:
            result = graph.ask_question_node(interview_state())

        self.assertIn(result["question_category"], interview_state()["skills"])
        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertIn("Target role: AI Engineer", prompt)
        self.assertIn("Relevant experience: 2 years", prompt)
        self.assertIn("Selected difficulty: Beginner", prompt)
        self.assertIn("RAG, guardrails", prompt)

    def test_beginner_one_year_profile_gets_foundational_skill_question_prompt(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(
            content="What does RAG stand for, and why is it used with language models?"
        )
        state = interview_state(
            years_experience=1.0,
            level="Beginner",
            skills=["RAG"],
        )
        with patch.object(graph, "get_llm", return_value=llm) as get_llm:
            result = graph.ask_question_node(state)

        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertEqual(result["question_category"], "RAG")
        self.assertIn("Beginner: Test one foundational idea", prompt)
        self.assertIn("system design, production architecture", prompt)
        self.assertIn("Experience is context only", prompt)
        self.assertIn("What does RAG stand for?", prompt)
        self.assertLessEqual(len(result["current_question"].split()), 25)

    def test_followup_prompt_cannot_escalate_beginner_difficulty(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(
            content="Can you give a simple example of retrieved context?"
        )
        repository = Mock()
        with (
            patch.object(graph, "get_llm", return_value=llm) as get_llm,
            patch.object(graph, "InterviewRepository", return_value=repository),
        ):
            graph.followup_node(interview_state(years_experience=0.5))

        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertIn("same or a lower difficulty", prompt)
        self.assertIn("Beginner questions", prompt)
        self.assertIn("6 months", prompt)
        self.assertIn("single most important missing detail", prompt)

    def test_evaluation_prompt_requires_direct_second_person_feedback(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(
            content="Score: 8/10\n\n**What you did well:** You explained the trade-offs."
        )
        repository = Mock()
        with (
            patch.object(graph, "get_llm", return_value=llm) as get_llm,
            patch.object(graph, "InterviewRepository", return_value=repository),
        ):
            graph.evaluate_node(interview_state())

        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertIn("Address the user directly as", prompt)
        self.assertIn("Never call them", prompt)
        self.assertIn("What you did well", prompt)
        self.assertIn("Do not demand advanced terminology", prompt)
        self.assertIn("Stronger sample answer", prompt)

    def test_summary_averages_zero_scores_and_ignores_followup_probes(self):
        llm = Mock()
        llm.invoke.return_value = SimpleNamespace(content="Final scorecard")
        repository = SimpleNamespace(
            create_or_update_session=lambda *args, **kwargs: None,
            close=lambda: None,
        )
        state = interview_state(
            transcript=[
                {"action": "evaluate", "question": "Q1", "score": 0, "user_answer": ""},
                {"action": "followup", "question": "Probe", "score": None, "user_answer": "Short"},
                {"action": "evaluate", "question": "Q2", "score": 8, "user_answer": "Answer"},
            ]
        )
        with (
            patch.object(graph, "get_llm", return_value=llm) as get_llm,
            patch.object(graph, "InterviewRepository", return_value=repository),
        ):
            result = graph.summarize_node(state)

        self.assertEqual(result["overall_summary"], "Final scorecard")
        prompt = get_llm.return_value.invoke.call_args.args[0][0].content
        self.assertIn("Average score calculated by the system: 4.0/10", prompt)
        self.assertIn("Number of evaluated answers: 2", prompt)
        self.assertIn("Address the user", prompt)
        self.assertIn("do not treat lack of senior-level architecture", prompt)
        self.assertIn("Feedback across your answers", prompt)
        self.assertIn("Strengths", prompt)
        self.assertIn("Areas to improve", prompt)
        self.assertIn("Next steps", prompt)


if __name__ == "__main__":
    unittest.main()
