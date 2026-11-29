import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest


APP_PATH = Path(__file__).resolve().parents[1] / "app.py"


class InterviewAppUiTests(unittest.TestCase):
    def test_topic_learning_navigation_resets_scroll_and_manual_role_is_blank(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])

        app.button(key="sidebar_nav_Topic Learning").click().run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        self.assertFalse(app.session_state["tl_scroll_to_top"])
        self.assertTrue(
            any("scrollPageToTop" in element.value for element in app.html)
        )

        app.button(key="sidebar_nav_Mock Interview").click().run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        banner_text = "\n".join(
            str(element.value) for element in app.markdown if hasattr(element, "value")
        )
        self.assertIn("Practice role-focused questions", banner_text)

        app.button(key="choose_manual_setup").click().run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        role_input = app.text_input(key="manual_target_role")
        self.assertEqual(role_input.value, "")
        self.assertEqual(role_input.proto.placeholder, "e.g. AI engineer")

    def test_sidebar_secondary_navigation_uses_high_contrast_styles(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        style_blocks = [
            str(element.value)
            for element in app.markdown
            if hasattr(element, "value") and "stSidebar" in str(element.value)
        ]
        self.assertTrue(style_blocks)
        styles = "\n".join(style_blocks)
        self.assertIn("background: #1E293B", styles)
        self.assertIn("color: #CBD5E1", styles)

    def test_latest_career_coach_page_remains_available_in_sidebar(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])

        app.button(key="sidebar_nav_Career Story Coach").click().run(timeout=30)

        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        self.assertEqual(app.session_state["active_feature"], "Career Story Coach")

    def test_interview_feedback_pauses_before_next_question_and_final_scorecard(self):
        app = AppTest.from_file(str(APP_PATH)).run(timeout=30)
        app.session_state["active_feature"] = "Mock Interview"
        app.session_state["interview_phase"] = "feedback"
        app.session_state["interview_ended"] = False
        app.session_state["audio_playing"] = False
        app.session_state["question_num"] = 1
        app.session_state["main_questions_asked"] = 1
        app.session_state["max_questions"] = 2
        app.session_state["current_question"] = "What does RAG mean?"
        app.session_state["feedback"] = (
            "Score: 8/10\n\n"
            "**What you did well:** You explained the purpose.\n\n"
            "**Stronger sample answer:** RAG retrieves useful context."
        )
        app.run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        rendered_text = "\n".join(
            str(element.value) for element in app.markdown if hasattr(element, "value")
        )
        self.assertIn("Feedback for Question 1", rendered_text)
        self.assertIn("Stronger sample answer", rendered_text)
        self.assertTrue(
            any(button.label == "Continue to Question 2" for button in app.button)
        )

        app.session_state["main_questions_asked"] = 2
        app.session_state["max_questions"] = 2
        app.run(timeout=30)
        self.assertFalse(app.exception, [exc.message for exc in app.exception])
        self.assertTrue(
            any(button.label == "View your final scorecard" for button in app.button)
        )


if __name__ == "__main__":
    unittest.main()
