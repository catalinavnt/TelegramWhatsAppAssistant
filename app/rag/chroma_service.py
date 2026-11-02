import chromadb
import os
import time

CHROMA_DB_PATH = os.getenv(
    "CHROMA_DB_PATH",
    "./chroma_db"
)

CHROMA_COLLECTION_NAME = os.getenv(
    "CHROMA_COLLECTION_NAME",
    "knowledge"
)

CHROMA_HOST = os.getenv("CHROMA_HOST")

CHROMA_PORT = int(
    os.getenv("CHROMA_PORT", "8000")
)

def create_chroma_client():
    if not CHROMA_HOST:
        return chromadb.PersistentClient(
            path=CHROMA_DB_PATH
        )

    for attempt in range(30):
        try:
            remote_client = chromadb.HttpClient(
                host=CHROMA_HOST,
                port=CHROMA_PORT
            )

            remote_client.heartbeat()

            return remote_client

        except Exception:
            if attempt == 29:
                raise

            time.sleep(2)

client = create_chroma_client()

collection = client.get_or_create_collection(
    name=CHROMA_COLLECTION_NAME
)

def upsert_chunks(
        ids: list[str],
        documents: list[str],
        embeddings: list[list[float]],
        metadatas: list[dict]
) -> None:

    collection.upsert(
        ids=ids,
        documents=documents,
        embeddings=embeddings,
        metadatas=metadatas
    )