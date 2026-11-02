import os
import unittest
from unittest.mock import patch

import httpx

from app.services.telegram_service import (
    send_telegram_message,
    TelegramSendRejected,
    TelegramDeliveryUnknown,
)

class TelegramServiceTests(unittest.TestCase):

    def setUp(self):
        environment_patch = patch.dict(
            os.environ,
            {"TELEGRAM_BOT_TOKEN": "test-token"}
        )
        environment_patch.start()
        self.addCleanup(environment_patch.stop)

    def test_successful_send(self):
        response = httpx.Response(
            200,
            json={
                "ok": True,
                "result": {
                    "message_id": 123
                }
            }
        )

        with patch(
            "app.services.telegram_service.httpx.Client"
        ) as client_class:
            client = client_class.return_value.__enter__.return_value
            client.post.return_value = response

            result = send_telegram_message(
                chat_id=123456,
                message="Test message"
            )

            self.assertEqual(
                result["result"]["message_id"],
                123
            )
            client.post.assert_called_once()

    def test_error_responses(self):
        cases = [
            (
                "http_rejection",
                httpx.Response(403, json={"ok": False}),
                TelegramSendRejected
            ),
            (
                "server_error",
                httpx.Response(500, json={"ok": False}),
                TelegramDeliveryUnknown
            ),
            (
                "invalid_json",
                httpx.Response(200, content=b"not-json"),
                TelegramDeliveryUnknown
            ),
            (
                "unexpected_json_type",
                httpx.Response(200, json=[]),
                TelegramDeliveryUnknown
            ),
            (
                "explicit_failure",
                httpx.Response(200, json={"ok": False}),
                TelegramSendRejected
            ),
            (
                "missing_message_id",
                httpx.Response(
                    200,
                    json={"ok": True, "result": {}}
                ),
                TelegramDeliveryUnknown
            ),
        ]

        for name, response, expected_error in cases:
            with self.subTest(name=name):
                with patch(
                    "app.services.telegram_service.httpx.Client"
                ) as client_class:
                    client = (
                        client_class.return_value.__enter__.return_value
                    )
                    client.post.return_value = response

                    with self.assertRaises(expected_error):
                        send_telegram_message(
                            chat_id=123456,
                            message="Test message"
                        )


    def test_network_timeout(self):
        with patch(
            "app.services.telegram_service.httpx.Client"
        ) as client_class:
            client = client_class.return_value.__enter__.return_value
            client.post.side_effect = httpx.ReadTimeout(
                "Simulated timeout"
            )

            with self.assertRaises(TelegramDeliveryUnknown):
                send_telegram_message(
                    chat_id=123456,
                    message="Test message"
                )

if __name__ == "__main__":
    unittest.main()