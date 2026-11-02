import unittest
from unittest.mock import patch

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

load_dotenv()

from app.database.models import TelegramUpdate
from app.services.telegram_queue_service import (
    enqueue_telegram_update,
    TelegramRateLimitExceeded,
    TelegramQueueFull,
)


class TelegramQueueLimitTests(unittest.TestCase):

    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        self.addCleanup(self.engine.dispose)

        TelegramUpdate.__table__.create(self.engine)

    def enqueue(self, update_id, chat_id="123456"):
        with Session(self.engine) as db:
            return enqueue_telegram_update(
                db=db,
                update_id=update_id,
                chat_id=chat_id,
                message_text="Test message"
            )

    @patch(
        "app.services.telegram_queue_service.MAX_MESSAGES_PER_MINUTE",
        2
    )
    def test_rate_limit_preserves_duplicate_handling(self):
        self.assertTrue(self.enqueue(1))
        self.assertTrue(self.enqueue(2))

        self.assertFalse(self.enqueue(1))

        with self.assertRaises(TelegramRateLimitExceeded):
            self.enqueue(3)

        with Session(self.engine) as db:
            self.assertEqual(
                db.query(TelegramUpdate).count(),
                2
            )

    @patch(
        "app.services.telegram_queue_service.MAX_ACTIVE_PER_CHAT",
        1
    )
    def test_active_chat_limit(self):
        self.assertTrue(self.enqueue(1))

        with self.assertRaises(TelegramRateLimitExceeded):
            self.enqueue(2)

        self.assertTrue(
            self.enqueue(3, chat_id="654321")
        )

    @patch(
        "app.services.telegram_queue_service.MAX_QUEUE_SIZE",
        1
    )
    def test_global_queue_limit(self):
        self.assertTrue(self.enqueue(1))

        with self.assertRaises(TelegramQueueFull):
            self.enqueue(2, chat_id="654321")

        self.assertFalse(self.enqueue(1))


if __name__ == "__main__":
    unittest.main()