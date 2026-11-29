import unittest

from pydantic import ValidationError

from interview_profile import (
    InterviewProfile,
    build_known_role_skill_question,
    build_interview_intro,
    build_role_skill_question_fallback,
    build_role_skill_question_prompt,
    build_readiness_fallback,
    build_readiness_classification_prompt,
    build_voice_setup_question,
    classify_readiness_intent,
    format_experience,
    is_negative_confirmation,
    is_profile_confirmation,
    is_repeat_question_request,
    is_ready_confirmation,
    normalize_experience_input,
    parse_difficulty,
    parse_difficulty_with_classifier,
    parse_experience_years,
    parse_language,
    parse_profile_correction,
    parse_spoken_number,
)


class InterviewProfileTests(unittest.TestCase):
    def test_profile_normalizes_role_and_deduplicates_skills(self):
        profile = InterviewProfile(
            role="  AI   Engineer ",
            years_experience=2,
            difficulty="Beginner",
            max_questions=5,
            skills="RAG, guardrails, rag, and LLMs",
        )

        self.assertEqual(profile.role, "AI Engineer")
        self.assertEqual(profile.skills, ["RAG", "guardrails", "LLMs"])

    def test_profile_stores_fractional_years(self):
        profile = InterviewProfile(
            role="AI Engineer",
            years_experience=0.5,
            difficulty="Beginner",
            max_questions=5,
        )
        self.assertEqual(profile.years_experience, 0.5)
        self.assertEqual(normalize_experience_input(6, "Months"), 0.5)
        self.assertEqual(normalize_experience_input(0.5, "Years"), 0.5)

    def test_experience_accepts_months_and_normalizes_to_fractional_years(self):
        examples = {
            "six months": 0.5,
            "half a year": 0.5,
            "one and a half years": 1.5,
            "1 year and 6 months": 1.5,
            "I have 6 months of experience": 0.5,
            "no prior experience": 0.0,
        }
        for spoken_value, expected_years in examples.items():
            with self.subTest(spoken_value=spoken_value):
                self.assertEqual(
                    parse_experience_years(spoken_value),
                    expected_years,
                )
        self.assertEqual(format_experience(0.5), "6 months")
        self.assertEqual(format_experience(1.5), "1 year and 6 months")

    def test_skills_can_be_omitted_to_use_role_topics(self):
        profile = InterviewProfile(
            role="AI Engineer",
            years_experience=0,
            difficulty="Beginner",
            max_questions=5,
        )

        self.assertEqual(profile.skills, [])

    def test_skill_prompt_is_generated_for_the_selected_role(self):
        prompt = build_role_skill_question_prompt("Cybersecurity Analyst")
        fallback = build_role_skill_question_fallback("Cybersecurity Analyst")
        self.assertIn("Cybersecurity Analyst", prompt)
        self.assertIn("up to three examples", prompt)
        self.assertIn("core competencies", prompt)
        self.assertIn("UNCERTAIN", prompt)
        self.assertNotIn("RAG", prompt)
        self.assertIn("Cybersecurity Analyst", fallback)
        self.assertIn("no preference", fallback)

    def test_voice_setup_questions_are_conversational_and_role_aware(self):
        self.assertEqual(
            build_voice_setup_question("role", "target"),
            "Hi, I'm your VoiceLearn AI mock interviewer. I'll ask a few quick "
            "questions to tailor the interview to you. To start, what role are "
            "you hoping to interview for?",
        )
        self.assertIn(
            "For your Cybersecurity Analyst interview",
            build_voice_setup_question("years_experience", "Cybersecurity Analyst"),
        )
        self.assertIn(
            "Easy or beginner-friendly",
            build_voice_setup_question("difficulty", "AI Engineer"),
        )
        self.assertIn(
            "one to ten",
            build_voice_setup_question("max_questions", "AI Engineer"),
        )
        self.assertEqual(
            build_voice_setup_question("language", "AI Engineer"),
            "Which language would you prefer to use during the interview: "
            "English, Hindi, or Hinglish?",
        )

    def test_ai_engineer_skill_examples_use_the_approved_relevant_prompt(self):
        question = build_known_role_skill_question("AI Engineer")

        self.assertIn("Python and data preparation", question)
        self.assertIn("machine-learning fundamentals and model evaluation", question)
        self.assertIn("building LLM applications such as RAG", question)
        self.assertIn("no preference", question)
        self.assertIsNone(build_known_role_skill_question("Cybersecurity Analyst"))

    def test_invalid_question_count_is_rejected(self):
        with self.assertRaises(ValidationError):
            InterviewProfile(
                role="AI Engineer",
                years_experience=2,
                difficulty="Beginner",
                max_questions=11,
                skills=[],
            )

    def test_spoken_values_accept_words_and_enforce_ranges(self):
        self.assertEqual(parse_spoken_number("five questions", 1, 10), 5)
        self.assertEqual(parse_spoken_number("two years", 0, 60), 2)
        with self.assertRaises(ValueError):
            parse_spoken_number("eleven", 1, 10)

    def test_difficulty_language_and_correction_parsing(self):
        self.assertEqual(parse_difficulty("intermediate level"), "Intermediate")
        self.assertEqual(parse_difficulty("easy or beginner-friendly"), "Beginner")
        self.assertEqual(parse_difficulty("somewhere in the middle"), "Intermediate")
        self.assertEqual(parse_difficulty("challenging"), "Advanced")
        self.assertEqual(
            parse_difficulty_with_classifier(
                "I want a gentle introduction",
                lambda prompt: "Beginner",
            ),
            "Beginner",
        )
        with self.assertRaisesRegex(ValueError, "describe that another way"):
            parse_difficulty_with_classifier(
                "Whatever is fine",
                lambda prompt: "UNCLEAR",
            )
        self.assertEqual(parse_language("Hinglish"), "Hinglish")
        self.assertEqual(
            parse_profile_correction("change difficulty to advanced"),
            ("difficulty", "advanced"),
        )
        self.assertEqual(
            parse_profile_correction("My experience is six months, not years"),
            ("years_experience", "six months"),
        )
        self.assertEqual(
            parse_profile_correction("six months"),
            ("years_experience", "six months"),
        )
        self.assertEqual(
            parse_profile_correction("I want to focus on SIEM"),
            ("skills", "SIEM"),
        )

    def test_confirmation_intents_are_distinct(self):
        self.assertTrue(is_profile_confirmation("go ahead"))
        self.assertTrue(is_profile_confirmation("that sounds good"))
        self.assertTrue(is_ready_confirmation("I am ready"))
        self.assertTrue(is_ready_confirmation("let's proceed"))
        self.assertTrue(is_ready_confirmation("let's go ahead"))
        self.assertTrue(is_ready_confirmation("yes, go ahead"))
        self.assertTrue(is_ready_confirmation("we can proceed"))
        self.assertTrue(is_ready_confirmation("we can begin"))
        self.assertTrue(is_ready_confirmation("we can get started"))
        self.assertTrue(is_negative_confirmation("not yet"))
        self.assertFalse(is_ready_confirmation("no"))
        self.assertEqual(
            classify_readiness_intent("we can proceed", lambda prompt: "UNCLEAR"),
            "ready",
        )
        self.assertEqual(
            classify_readiness_intent(
                "Let's do this",
                lambda prompt: "READY",
            ),
            "ready",
        )
        self.assertEqual(
            classify_readiness_intent(
                "What was that?",
                lambda prompt: "UNCLEAR",
            ),
            "unclear",
        )
        self.assertIn(
            "READY, NOT_READY, or UNCLEAR",
            build_readiness_classification_prompt("Let's do this"),
        )
        clarification, should_pause = build_readiness_fallback(0)
        self.assertIn("begin or change", clarification)
        self.assertFalse(should_pause)
        pause_message, should_pause = build_readiness_fallback(1)
        self.assertIn("pause here", pause_message)
        self.assertTrue(should_pause)

    def test_interview_intro_is_localized_and_includes_question_count(self):
        for language in ("English", "Hindi", "Hinglish"):
            with self.subTest(language=language):
                profile = InterviewProfile(
                    role="AI Engineer",
                    years_experience=2,
                    difficulty="Beginner",
                    max_questions=5,
                    language=language,
                )
                intro = build_interview_intro(profile)
                self.assertIn("5", intro)
                repeat_word = {
                    "English": "repeat",
                    "Hindi": "दोबारा",
                    "Hinglish": "dobara",
                }[language]
                self.assertIn(repeat_word, intro.lower())
        self.assertEqual(
            build_interview_intro(
                InterviewProfile(
                    role="AI Engineer",
                    years_experience=1,
                    difficulty="Beginner",
                    max_questions=5,
                    language="English",
                )
            ),
            "Your mock interview starts now. We’ll cover 5 questions. Take your "
            "time with each answer. I may ask a short follow-up if I need "
            "clarification. You can ask me to repeat any question at any time. "
            "Let’s begin.",
        )

    def test_repeat_question_commands_are_specific(self):
        self.assertTrue(is_repeat_question_request("Could you repeat the question?"))
        self.assertTrue(is_repeat_question_request("Please say that again"))
        self.assertFalse(
            is_repeat_question_request(
                "I would repeat the question after reviewing the evidence."
            )
        )


if __name__ == "__main__":
    unittest.main()
