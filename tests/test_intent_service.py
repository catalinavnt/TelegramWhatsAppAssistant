import unittest
from unittest.mock import patch

import httpx

from app.services.intent_service import detect_intent


class IntentServiceTests(unittest.TestCase):
    def classify_with_response(self, content: str) -> str:
        response = httpx.Response(
            status_code=200,
            json={"message": {"content": content}},
            request=httpx.Request("POST", "http://ollama.test/api/chat"),
        )

        with patch("app.services.intent_service.httpx.Client") as client_class:
            client = client_class.return_value.__enter__.return_value
            client.post.return_value = response

            result = detect_intent(
                message="How much do your services cost?",
                history=[],
            )

            client.post.assert_called_once()
            return result

    def test_returns_valid_intent(self):
        self.assertEqual(
            self.classify_with_response('{"intent": "knowledge"}'),
            "knowledge",
        )

    def test_unknown_intent_falls_back_to_out_of_scope(self):
        self.assertEqual(
            self.classify_with_response('{"intent": "unknown"}'),
            "out_of_scope",
        )

    def test_invalid_model_json_falls_back_to_out_of_scope(self):
        self.assertEqual(
            self.classify_with_response("not valid JSON"),
            "out_of_scope",
        )


if __name__ == "__main__":
    unittest.main()