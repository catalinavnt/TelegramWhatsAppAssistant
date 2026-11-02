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

    documents = json.loads(
        fixture_path.read_text(encoding="utf-8")
    )

    base_url = os.getenv(
        "API_BASE_URL",
        "http://127.0.0.1:8000"
    )

    with httpx.Client(
        base_url=base_url,
        headers={"X-API-Key": api_key},
        timeout=30.0
    ) as client:
        response = client.get("/knowledge")
        response.raise_for_status()

        existing_documents = response.json()

        for document in documents:
            matches = [
                existing
                for existing in existing_documents
                if existing.get("source") == document["source"]
            ]

            if len(matches) > 1:
                raise RuntimeError(
                    "Multiple documents have the same source"
                )

            if matches:
                existing = matches[0]

                if any(
                    existing.get(field) != document[field]
                    for field in (
                        "title",
                        "content",
                        "category",
                        "source"
                    )
                ):
                    raise RuntimeError(
                        "An existing demo document has different content"
                    )

                print(f"Already exists: document {existing['id']}")
                continue

            response = client.post(
                "/knowledge",
                json=document
            )
            response.raise_for_status()

            created = response.json()

            print(
                f"Created document {created['id']}: "
                f"{created['title']}"
            )


if __name__ == "__main__":
    main()