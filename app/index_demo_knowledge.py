import json
import os

from pathlib import Path

import httpx
from dotenv import load_dotenv

load_dotenv()


def main():
    api_key = os.getenv("ADMIN_API_KEY")

    if not api_key:
        raise RuntimeError("ADMIN_API_KEY is not configured")

    fixture_path = (
        Path(__file__).resolve().parent
        / "data"
        / "knowledge_demo.json"
    )

    expected_documents = json.loads(
        fixture_path.read_text(encoding="utf-8")
    )

    base_url = os.getenv(
        "API_BASE_URL",
        "http://127.0.0.1:8000"
    )

    with httpx.Client(
        base_url=base_url,
        headers={"X-API-Key": api_key},
        timeout=300.0
    ) as client:
        response = client.get("/knowledge")
        response.raise_for_status()

        saved_documents = response.json()
        documents_to_index = []

        for expected in expected_documents:
            matches = [
                document
                for document in saved_documents
                if document.get("source") == expected["source"]
            ]

            if len(matches) != 1:
                raise RuntimeError(
                    "Each demo source must match exactly one "
                    "saved document. Check the seed step."
                )

            document = matches[0]

            if any(
                document.get(field) != expected[field]
                for field in (
                    "title",
                    "content",
                    "category",
                    "source"
                )
            ):
                raise RuntimeError(
                    "A saved document differs from the demo fixture"
                )

            documents_to_index.append(document)

        total_chunks = 0

        for document in documents_to_index:
            response = client.post(
                f"/knowledge/{document['id']}/index"
            )
            response.raise_for_status()

            chunk_count = response.json()["indexed_chunks"]

            if type(chunk_count) is not int or chunk_count <= 0:
                raise RuntimeError(
                    "Indexing did not produce any chunks"
                )

            total_chunks += chunk_count

            print(
                f"Document {document['id']}: "
                f"{chunk_count} chunks indexed"
            )

    print(f"Indexed documents: {len(documents_to_index)}")
    print(f"Total indexed chunks: {total_chunks}")


if __name__ == "__main__":
    main()