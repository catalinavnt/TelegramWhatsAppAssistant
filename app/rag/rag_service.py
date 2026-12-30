import os
import httpx
import json

from app.rag.retrieval_service import retrieve_relevant_chunks
from app.services.language_service import resolve_response_language

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:8b"
)

def answer_with_rag(
        question: str,
        top_k: int = 3
) -> str:

    chunks = retrieve_relevant_chunks(
        query=question,
        top_k=top_k,
        max_distance=1.4
    )

    chunks = [
        chunk
        for chunk in chunks
        if is_chunk_relevant(
            question=question,
            chunk=chunk["content"]
        )
    ]

    if not chunks:
        return generate_no_context_response(question)

    response_language = resolve_response_language(
        latest_message=question
    )

    context_parts = []

    for index, chunk in enumerate(chunks, start=1):
        context_parts.append(
            f"""
Source: {index}
Title: {chunk["metadata"].get("title")}
Category: {chunk["metadata"].get("category")}
Content:
{chunk["content"]}
"""
        )

    context = "\n".join(context_parts)

    system_prompt = f"""
You are a business assistant for Telegram.

REQUIRED RESPONSE LANGUAGE: {response_language}

You MUST write the entire answer in {response_language}.

Answer using ONLY the provided knowledge context.

Rules:
- Do not invent facts.
- Do not use outside knowledge.
- Every factual claim must be supported by the provided context.
- Absence of information is NOT evidence that something is false.
- If the context does not contain enough information to answer,
  say clearly that the information is not available.
- Answer naturally and concisely.
"""

    user_prompt = f"""
Knowledge context:

{context}

User question:
{question}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "system",
                "content": system_prompt
            },
            {
                "role": "user",
                "content": user_prompt
            }
        ],
        "stream": False,
        "think": False
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

    return response.json()["message"]["content"]


def generate_no_context_response(question: str) -> str:
    response_language = resolve_response_language(
        latest_message=question
    )

    if response_language is None:
        response_language = "English"

    prompt = f"""
You are a business assistant for Telegram.

REQUIRED RESPONSE LANGUAGE: {response_language}

The knowledge base does not contain enough information
to answer the user's question.

Rules:
- Do not invent information.
- Absence of information does not mean the answer is no.
- Clearly state that the requested information is not available
  in the knowledge base.
- Keep the answer brief and natural.

User question:
{question}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False,
        "think": False,
        "options": {
            "temperature": 0
        }
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

    return response.json()["message"]["content"]


def is_chunk_relevant(
    question: str,
    chunk: str
) -> bool:

    prompt = f"""
Determine whether the provided knowledge chunk contains information
that can directly help answer the user's question.

User question:
{question}

Knowledge chunk:
{chunk}

Rules:
- Answer true only if the chunk contains information relevant enough
  to support an answer.
- Related topic alone is not enough.
- Do not infer facts that are absent.
- Return JSON only:

{{
  "relevant": true
}}
"""

    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False,
        "format": "json",
        "think": False,
        "options": {
            "temperature": 0
        }
    }

    with httpx.Client(timeout=60.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

    data = response.json()

    try:
        result = json.loads(
            data["message"]["content"]
        )

        return result.get("relevant", False) is True

    except (json.JSONDecodeError, KeyError, TypeError):
        return False