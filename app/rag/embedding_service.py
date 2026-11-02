import httpx
import os

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_EMBEDDING_MODEL = os.getenv(
    "OLLAMA_EMBEDDING_MODEL",
    "qwen3-embedding:0.6b"
)

def create_embeddings(
        texts: list[str]
) -> list[list[float]]:

    if not texts:
        return []

    payload = {
        "model": OLLAMA_EMBEDDING_MODEL,
        "input": texts
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/embed",
            json=payload
        )

        response.raise_for_status()

    return response.json()["embeddings"]