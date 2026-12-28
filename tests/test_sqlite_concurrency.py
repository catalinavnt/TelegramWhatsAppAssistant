import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

from dotenv import load_dotenv
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import NullPool

load_dotenv()

from app.database.database import Base
from app.database.models import Message, TelegramUpdate
from app.services.telegram_worker_service import prepare_telegram_reply

with patch.object(Base.metadata, "create_all"):
    from app.main import app


class SQLiteConcurrencyTests(unittest.TestCase):
    def test_webhook_enqueues_second_chat_while_worker_waits_for_ollama(self):
        started = threading.Event()
        release = threading.Event()

        def slow_ollama(**kwargs):
            started.set()
            if not release.wait(timeout=10):
                raise TimeoutError("Test did not release the Ollama stub")
            return "general"

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assistant.db"
            engine = create_engine(f"sqlite:///{path.as_posix()}", poolclass=NullPool)
            Base.metadata.create_all(engine)
            sessions = sessionmaker(bind=engine, autoflush=False)

            def prepare_first_reply():
                with sessions() as db:
                    return prepare_telegram_reply(db, 101)

            with (
                patch.dict(os.environ, {"TELEGRAM_WEBHOOK_SECRET": "test-secret"}),
                patch("app.services.telegram_queue_service.SessionLocal", sessions),
                patch("app.services.chat_service.detect_intent", side_effect=slow_ollama),
                patch("app.services.chat_service.generate_response", return_value="First reply"),
                TestClient(app) as client,
                ThreadPoolExecutor(max_workers=1) as pool,
            ):
                def send_update(update_id, chat_id, message):
                    return client.post(
                        "/telegram/webhook",
                        headers={"X-Telegram-Bot-Api-Secret-Token": "test-secret"},
                        json={
                            "update_id": update_id,
                            "message": {
                                "chat": {"id": chat_id, "type": "private"},
                                "text": message,
                            },
                        },
                    )

                self.assertEqual(send_update(101, 1001, "First message").json(), {"status": "queued"})
                first = pool.submit(prepare_first_reply)
                try:
                    self.assertTrue(started.wait(timeout=5), "Worker never reached Ollama")
                    second = send_update(102, 1002, "Second message")
                    self.assertEqual(second.status_code, 200, second.text)
                    self.assertEqual(second.json(), {"status": "queued"})
                    self.assertFalse(first.done())
                    with sessions() as db:
                        self.assertEqual(db.get(TelegramUpdate, 101).status, "processing")
                        saved = db.get(TelegramUpdate, 102)
                        self.assertEqual(saved.status, "pending")
                        self.assertEqual(saved.message_text, "Second message")
                finally:
                    release.set()

                self.assertTrue(first.result(timeout=5))
                with sessions() as db:
                    self.assertEqual(db.get(TelegramUpdate, 101).status, "ready")
                    self.assertEqual(
                        [(msg.role, msg.content) for msg in db.query(Message).order_by(Message.id)],
                        [("user", "First message"), ("assistant", "First reply")],
                    )
            engine.dispose()