from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database.models import TelegramUpdate
from app.services.chat_service import process_message

from app.services.telegram_service import (
    send_telegram_message,
    TelegramSendRejected,
    TelegramDeliveryUnknown,
)


MAX_PROCESSING_ATTEMPTS = 3


def prepare_telegram_reply(
        db: Session,
        update_id: int
) -> bool:

    claim = (
        update(TelegramUpdate)
        .where(
            TelegramUpdate.update_id == update_id,
            TelegramUpdate.status == "pending",
            TelegramUpdate.attempts < MAX_PROCESSING_ATTEMPTS
        )
        .values(
            status="processing",
            attempts=TelegramUpdate.attempts + 1
        )
    )

    try:
        result = db.execute(claim)
        claimed = result.rowcount == 1
        db.commit()

    except Exception:
        db.rollback()
        raise

    if not claimed:
        return False

    try:
        queued_update = db.get(TelegramUpdate, update_id)

        reply, _, _ = process_message(
            db=db,
            phone=queued_update.chat_id,
            message=queued_update.message_text,
            auto_commit=False
        )

        if reply is not None and not reply.strip():
            raise ValueError("Generated reply must not be empty")

        queued_update.reply_text = reply

        if reply is None:
            queued_update.status = "done"
        else:
            queued_update.status = "ready"

        db.commit()

        return True

    except Exception:
        db.rollback()

        queued_update = db.get(TelegramUpdate, update_id)

        if queued_update is not None:
            if queued_update.attempts < MAX_PROCESSING_ATTEMPTS:
                queued_update.status = "pending"
            else:
                queued_update.status = "failed"

            db.commit()

        raise


def send_prepared_telegram_reply(
        db: Session,
        update_id: int
) -> bool:

    try:
        queued_update = db.get(TelegramUpdate, update_id)

        if queued_update is None or queued_update.status != "ready":
            db.rollback()
            return False

        chat_id = int(queued_update.chat_id)
        reply_text = queued_update.reply_text

        claim = (
            update(TelegramUpdate)
            .where(
                TelegramUpdate.update_id == update_id,
                TelegramUpdate.status == "ready"
            )
            .values(status="sending")
        )

        result = db.execute(claim)
        claimed = result.rowcount == 1
        db.commit()

    except Exception:
        db.rollback()
        raise

    if not claimed:
        return False

    try:
        send_telegram_message(
            chat_id=chat_id,
            message=reply_text
        )

        final_status = "done"

    except TelegramSendRejected:
        final_status = "failed"

    except TelegramDeliveryUnknown:
        final_status = "delivery_unknown"

    except Exception:
        final_status = "delivery_unknown"

    try:
        result = db.execute(
            update(TelegramUpdate)
            .where(
                TelegramUpdate.update_id == update_id,
                TelegramUpdate.status == "sending"
            )
            .values(status=final_status)
        )

        if result.rowcount != 1:
            raise RuntimeError(
                "Telegram update state changed unexpectedly"
            )

        db.commit()

    except Exception:
        db.rollback()
        raise

    print(
        f"Telegram update {update_id}: {final_status}"
    )

    return True