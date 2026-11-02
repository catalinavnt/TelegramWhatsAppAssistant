import unittest

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

load_dotenv()

from app.database.models import TelegramUpdate
from app.services.telegram_queue_service import (
    enqueue_telegram_update,
)

class TelegramQueueTests(unittest.TestCase):

    def test_duplicate_preserves_original_update(self):
        engine = create_engine("sqlite:///:memory:")

        try:
            TelegramUpdate.__table__.create(engine)

            with Session(engine) as db:
                first_inserted = enqueue_telegram_update(
                    db=db,
                    update_id=100,
                    chat_id="123456",
                    message_text="Original message"
                )

                second_inserted = enqueue_telegram_update(
                    db=db,
                    update_id=100,
                    chat_id="123456",
                    message_text="Changed message"
                )

                saved_update = db.get(TelegramUpdate, 100)

                self.assertTrue(first_inserted)
                self.assertFalse(second_inserted)

                self.assertEqual(
                    db.query(TelegramUpdate).count(),
                    1
                ) 

                self.assertEqual(
                    saved_update.message_text,
                    "Original message"
                )

                self.assertEqual(
                    saved_update.status,
                    "pending"
                )

        finally:
            engine.dispose()

if __name__ == "__main__":
    unittest.main()