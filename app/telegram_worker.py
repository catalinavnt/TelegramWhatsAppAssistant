import time

from filelock import FileLock, Timeout

from contextlib import contextmanager
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import update

load_dotenv()

from app.database.database import Base, engine, SessionLocal
from app.database.models import TelegramUpdate
from app.services.telegram_worker_service import (
    MAX_PROCESSING_ATTEMPTS,
    prepare_telegram_reply,
    send_prepared_telegram_reply,
)

@contextmanager
def single_worker_lock():
    database_path = engine.url.database

    if (
        engine.dialect.name != "sqlite"
        or not database_path
        or database_path == ":memory:"
    ):
        raise RuntimeError(
            "This worker requires a file-based SQLite database"
        )

    lock_path = Path(
        str(Path(database_path).resolve()) + ".worker.lock"
    )

    lock = FileLock(str(lock_path))

    try:
        lock.acquire(timeout=0)

    except Timeout:
        raise RuntimeError(
            "Another Telegram worker is already running"
        ) from None

    try:
        yield

    finally:
        lock.release()

def recover_interrupted_updates():
    with SessionLocal() as db:
        try:
            db.execute(
                update(TelegramUpdate)
                .where(
                    TelegramUpdate.status.in_(
                        ["pending", "processing"]
                    ),
                    TelegramUpdate.attempts >= MAX_PROCESSING_ATTEMPTS
                )
                .values(status="failed")
            )

            db.execute(
                update(TelegramUpdate)
                .where(
                    TelegramUpdate.status == "processing",
                    TelegramUpdate.attempts < MAX_PROCESSING_ATTEMPTS
                )
                .values(status="pending")
            )

            db.execute(
                update(TelegramUpdate)
                .where(
                    TelegramUpdate.status == "sending"
                )
                .values(status="delivery_unknown")
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

def process_next_update() -> bool:
    with SessionLocal() as db:
        queued_update = (
            db.query(
                TelegramUpdate.update_id,
                TelegramUpdate.status
            )
            .filter(
                TelegramUpdate.status.in_(
                    ["pending", "ready"]
                )
            )
            .order_by(
                TelegramUpdate.created_at.asc(),
                TelegramUpdate.update_id.asc()
            )
            .first()
        )

        if queued_update is None:
            return False

        update_id, status = queued_update

        if status == "pending":
            prepare_telegram_reply(
                db=db,
                update_id=update_id
            )

        else:
            send_prepared_telegram_reply(
                db=db,
                update_id=update_id
            )

        return True


def main():
    with single_worker_lock():
        Base.metadata.create_all(bind=engine)
        recover_interrupted_updates()

        print("Telegram worker started.", flush=True)

        while True:
            try:
                process_next_update()

            except Exception as error:
                print(
                    f"Worker error: {type(error).__name__}",
                    flush=True
                )

            time.sleep(1)

if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print("Telegram worker stopped.", flush=True)