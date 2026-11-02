import os

from pathlib import Path

import chromadb
from dotenv import load_dotenv

load_dotenv()


def main():
    host = os.getenv("CHROMA_HOST")

    if host:
        client = chromadb.HttpClient(
            host=host,
            port=int(os.getenv("CHROMA_PORT", "8000"))
        )

        print("Storage: Chroma server")

    else:
        path = Path(
            os.getenv("CHROMA_DB_PATH", "./chroma_db")
        ).resolve()

        if not (path / "chroma.sqlite3").is_file():
            print("Local Chroma database was not found.")
            return

        client = chromadb.PersistentClient(
            path=str(path)
        )

        print(f"Storage: {path}")

    collections = client.list_collections()

    if not collections:
        print("No collections found.")
        return

    for item in collections:
        name = item if isinstance(item, str) else item.name

        collection = client.get_collection(name=name)

        print(
            f"Collection: {name}, "
            f"records: {collection.count()}"
        )


if __name__ == "__main__":
    main()