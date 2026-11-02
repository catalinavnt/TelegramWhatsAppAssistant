import unittest
from unittest.mock import patch

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

load_dotenv()

from app.database.models import TelegramUpdate
from app.services.telegram_service import (
    TelegramSendRejected,
    TelegramDeliveryUnknown,
)
from app.services.telegram_worker_service import (
    send_prepared_telegram_reply,
)


class TelegramWorkerDeliveryTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        self.addCleanup(self.engine.dispose)

        TelegramUpdate.__table__.create(self.engine)

        self.db = Session(self.engine)
        self.addCleanup(self.db.close)

        self.db.add(
            TelegramUpdate(
                update_id=100,
                chat_id="123456",
                message_text="Hello",
                reply_text="Hello!",
                status="ready",
                attempts=1
            )
        )
        self.db.commit()

    def test_success_is_not_sent_twice(self):
        with patch(
            "app.services.telegram_worker_service.send_telegram_message"
        ) as send:
            first = send_prepared_telegram_reply(self.db, 100)
            second = send_prepared_telegram_reply(self.db, 100)

            self.assertTrue(first)
            self.assertFalse(second)
            send.assert_called_once_with(
                chat_id=123456,
                message="Hello!"
            )

        self.assertEqual(
            self.db.get(TelegramUpdate, 100).status,
            "done"
        )

    def test_rejection_marks_failed(self):
        with patch(
            "app.services.telegram_worker_service.send_telegram_message",
            side_effect=TelegramSendRejected("Simulated rejection")
        ):
            send_prepared_telegram_reply(self.db, 100)

        self.assertEqual(
            self.db.get(TelegramUpdate, 100).status,
            "failed"
        )

    def test_uncertain_delivery_is_not_retried(self):
        with patch(
            "app.services.telegram_worker_service.send_telegram_message",
            side_effect=TelegramDeliveryUnknown("Simulated timeout")
        ) as send:
            send_prepared_telegram_reply(self.db, 100)
            second = send_prepared_telegram_reply(self.db, 100)

            self.assertFalse(second)
            send.assert_called_once()

        self.assertEqual(
            self.db.get(TelegramUpdate, 100).status,
            "delivery_unknown"
        )


if __name__ == "__main__":
    unittest.main()