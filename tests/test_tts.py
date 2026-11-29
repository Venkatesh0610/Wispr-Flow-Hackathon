import unittest
from unittest.mock import patch

from voice.tts import (
    default_voice_for_language,
    normalize_speech_text,
    synthesize_speech,
)


class TtsTests(unittest.TestCase):
    def test_normalizes_jargon_only_for_spoken_text(self):
        self.assertEqual(
            normalize_speech_text("RAG, e.g., LLMs"),
            "rag, for example, large language models",
        )

    def test_selects_language_defaults(self):
        self.assertEqual(default_voice_for_language("Hindi"), "hi-IN-SwaraNeural")
        self.assertEqual(default_voice_for_language("Hinglish"), "en-IN-NeerjaNeural")

    def test_selected_edge_voice_and_normalized_text_reach_synthesizer(self):
        captured = {}

        async def fake_edge_tts(text, voice):
            captured["text"] = text
            captured["voice"] = voice
            return b"audio"

        with (
            patch("voice.tts.settings.TTS_ENGINE", "edge-tts"),
            patch("voice.tts._edge_tts_bytes", side_effect=fake_edge_tts),
        ):
            result = synthesize_speech(
                "What is RAG, e.g., retrieval augmented generation?",
                language="English",
                voice="en-US-JennyNeural",
            )

        self.assertEqual(result, (b"audio", "audio/mpeg"))
        self.assertEqual(captured["voice"], "en-US-JennyNeural")
        self.assertIn("rag, for example", captured["text"])


if __name__ == "__main__":
    unittest.main()
