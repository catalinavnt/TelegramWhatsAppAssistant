import os
import sqlite3

from contextlib import closing
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import make_url

load_dotenv()


TABLES = (
    "contacts",
    "conversations",
    "messages",
    "leads",
    "knowledge_documents",
    "telegram_updates",
)


def main():
    database_url = os.getenv("DATABASE_URL")

    if not database_url:
        raise RuntimeError("DATABASE_URL is not configured")

    url = make_url(database_url)

    if (
        url.get_backend_name() != "sqlite"
        or not url.database
        or url.database == ":memory:"
    ):
        raise RuntimeError(
            "A file-based SQLite database is required"
        )

    database_path = Path(url.database).resolve()

    if not database_path.is_file():
        raise RuntimeError("The database file does not exist")

    print(f"Database: {database_path}")

    uri = database_path.as_uri() + "?mode=ro"

    with closing(sqlite3.connect(uri, uri=True)) as connection:
        connection.execute("BEGIN")

        existing_tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type = 'table'"
            )
        }

        for table in TABLES:
            if table not in existing_tables:
                print(f"{table}: not present")
                continue

            count = connection.execute(
                f'SELECT COUNT(*) FROM "{table}"'
            ).fetchone()[0]

            print(f"{table}: {count}")


if __name__ == "__main__":
    main()