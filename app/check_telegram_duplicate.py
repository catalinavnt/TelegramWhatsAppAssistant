import os

import httpx
from dotenv import load_dotenv

load_dotenv()

from app.database.database import SessionLocal
from app.database.models import TelegramUpdate

def main():
    webhook_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")

    if not webhook_secret:
        raise RuntimeError(
            "TELEGRAM_WEBHOOK_SECRET is not configured"
        )

    with SessionLocal() as db:
        saved_update = (
            db.query(TelegramUpdate)
            .filter(
                TelegramUpdate.status == "done",
                TelegramUpdate.reply_text.is_not(None)
            )
            .order_by(TelegramUpdate.created_at.desc())
            .first()
        )

        if saved_update is None:
            raise RuntimeError(
                "No completed Telegram message was found"
            )

        update_id = saved_update.update_id
        original_reply = saved_update.reply_text

        payload = {
            "update_id": update_id,
            "message": {
                "chat": {
                    "id": int(saved_update.chat_id),
                    "type": "private"
                },
                "text": saved_update.message_text
            }
        }

    with httpx.Client(timeout=10.0) as client:
        for attempt in range(1, 3):
            response = client.post(
                "http://127.0.0.1:8000/telegram/webhook",
                headers={
                    "X-Telegram-Bot-Api-Secret-Token":
                        webhook_secret
                },
                json=payload
            )

            response.raise_for_status()

            if response.json().get("status") != "duplicate":
                raise RuntimeError(
                    "The webhook did not recognise the duplicate"
                )

            print(f"Attempt {attempt}: duplicate recognised")

    with SessionLocal() as db:
        saved_update = db.get(TelegramUpdate, update_id)

        if (
            saved_update is None
            or saved_update.status != "done"
            or saved_update.reply_text != original_reply
        ):
            raise RuntimeError(
                "The completed update was unexpectedly changed"
            )

    print("Duplicate delivery check passed.")

if __name__ == "__main__":
    main()
