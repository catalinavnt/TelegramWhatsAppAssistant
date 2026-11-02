from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session
from sqlalchemy import func, select, text

from datetime import datetime, timedelta, timezone

from app.database.models import TelegramUpdate
from app.database.database import SessionLocal


MAX_MESSAGES_PER_MINUTE = 5
MAX_ACTIVE_PER_CHAT = 3
MAX_QUEUE_SIZE = 100

ACTIVE_STATUSES = (
    "pending",
    "processing",
    "ready",
    "sending",
)


class TelegramRateLimitExceeded(RuntimeError):
    """The chat exceeded its message or backlog limit."""


class TelegramQueueFull(RuntimeError):
    """The shared queue reached its active-work limit."""


def enqueue_telegram_update(
    db: Session,
    update_id: int,
    chat_id: str,
    message_text: str
) -> bool:

    try:
        db.execute(text("BEGIN IMMEDIATE"))

        existing_id = db.execute(
            select(TelegramUpdate.update_id)
            .where(TelegramUpdate.update_id == update_id)
        ).scalar_one_or_none()

        if existing_id is not None:
            db.rollback()
            return False

        window_start = (
            datetime.now(timezone.utc) - timedelta(seconds=60)
        )

        recent_count = db.execute(
            select(func.count())
            .select_from(TelegramUpdate)
            .where(
                TelegramUpdate.chat_id == chat_id,
                TelegramUpdate.created_at >= window_start
            )
        ).scalar_one()

        if recent_count >= MAX_MESSAGES_PER_MINUTE:
            raise TelegramRateLimitExceeded(
                "The chat exceeded its message rate limit"
            )

        active_chat_count = db.execute(
            select(func.count())
            .select_from(TelegramUpdate)
            .where(
                TelegramUpdate.chat_id == chat_id,
                TelegramUpdate.status.in_(ACTIVE_STATUSES)
            )
        ).scalar_one()

        if active_chat_count >= MAX_ACTIVE_PER_CHAT:
            raise TelegramRateLimitExceeded(
                "The chat has too many active updates"
            )

        active_queue_count = db.execute(
            select(func.count())
            .select_from(TelegramUpdate)
            .where(
                TelegramUpdate.status.in_(ACTIVE_STATUSES)
            )
        ).scalar_one()

        if active_queue_count >= MAX_QUEUE_SIZE:
            raise TelegramQueueFull(
                "The active update queue is full"
            )

        statement = (
            insert(TelegramUpdate.__table__)
            .values(
                update_id=update_id,
                chat_id=chat_id,
                message_text=message_text,
                status="pending",
                attempts=0
            )
            .on_conflict_do_nothing(
                index_elements=["update_id"]
            )
        )

        result = db.execute(statement)
        inserted = result.rowcount == 1

        db.commit()

        return inserted

    except Exception:
        db.rollback()
        raise


def store_telegram_update(
        update_id: int,
        chat_id: str,
        message_text: str
) -> bool:

    with SessionLocal() as db:
        db.connection().exec_driver_sql(
            "PRAGMA busy_timeout = 1000"
        )

    return enqueue_telegram_update(
            db=db,
            update_id=update_id,
            chat_id=chat_id,
            message_text=message_text
        )


def store_telegram_update(
    update_id: int,
    chat_id: str,
    message_text: str
) -> bool:

    with SessionLocal() as db:
        db.connection().exec_driver_sql(
            "PRAGMA busy_timeout = 1000"
        )

        return enqueue_telegram_update(
            db=db,
            update_id=update_id,
            chat_id=chat_id,
            message_text=message_text
        )