import unittest
from unittest.mock import patch

from app.services.language_service import resolve_response_language
from app.services.ollama_service import generate_human_agent_response


class LanguageServiceTests(unittest.TestCase):
    def test_english_handoff_with_company_name(self):
        message = "I'm Alex from GreenDesk. I'd like to speak to a human, please."
        history = [
            {"role": "user", "content": "I need a Telegram chatbot for my business."},
            {"role": "assistant", "content": "Could you share your name?"},
        ]

        with patch("app.services.language_service.detect_language_with_llm") as llm:
            reply = generate_human_agent_response(message=message, history=history)
            llm.assert_not_called()

        self.assertEqual(reply, "I'll transfer this conversation to a human agent.")

    def test_romanian_handoff_after_english_history(self):
        reply = generate_human_agent_response(
            message="Vreau sa vorbesc cu un operator.",
            history=[{"role": "user", "content": "How much does a chatbot cost?"}],
        )
        self.assertEqual(reply, "Voi transfera conversația către un operator uman.")

    def test_neutral_message_uses_history(self):
        history = [{"role": "user", "content": "My budget is in euros."}]

        with patch(
            "app.services.language_service.detect_language_with_llm",
            return_value="English",
        ) as llm:
            language = resolve_response_language(
                latest_message="1500 EUR",
                history=history,
            )

        llm.assert_called_once_with(latest_message="1500 EUR", history=history)
        self.assertEqual(language, "English")