import httpx
import os

from app.services.language_service import resolve_response_language

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:8b"
)

def generate_response(messages: list[dict]) -> str:
    latest_user_message = next(
        (
            item["content"]
            for item in reversed(messages)
            if item["role"] == "user"
        ),
        ""
    )

    response_language = resolve_response_language(
        latest_message=latest_user_message,
        history=messages[:-1]
    )

    print("RESPONSE LANGUAGE:", response_language)

    ollama_messages = [
        {
            "role": "system",
            "content": f"""
You are a helpful Telegram business assistant.
You are strictly a business customer-support assistant.

REQUIRED RESPONSE LANGUAGE: {response_language}

You MUST write the entire response in {response_language}.

Rules:
- Be concise and friendly.
- Answer naturally.
- Use conversation history when relevant.
- Do not invent company policies, prices or facts.
- If you do not know something, say so clearly.
- For acknowledgements or confirmations, respond briefly in the
  REQUIRED RESPONSE LANGUAGE and respect the conversation context.
- Do not restart the conversation or repeat a greeting after
  an acknowledgement.
- Do not introduce unrelated topics or offer unrelated advice.
- Acknowledge off-topic personal remarks only briefly, then
  redirect to the business scope without expanding on the topic.
- When the user only greets you, return a brief, friendly greeting.
- Do not ask a question or start lead qualification after a greeting alone.
- Do not imply agreement or acceptance when the user has not made a request.
- For acknowledgements, respond briefly without restarting the conversation.
Only assist with the company's products, services, customer support,
commercial inquiries, and normal conversational interaction related
to that role.

Do not perform unrelated tasks such as storytelling, creative writing,
homework, coding, roleplay, general-knowledge questions, or unrelated
content generation.

If the request is outside the business scope, politely explain that
you can only help with business-related questions and requests.
"""
        },
        *messages
    ]

    payload = {
        "model": OLLAMA_MODEL,
        "messages": ollama_messages,
        "stream": False,
        "think": False
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

        data = response.json()

    return data["message"]["content"]

def generate_human_agent_response(
    message: str,
    history: list[dict]
) -> str:

    response_language = resolve_response_language(
        latest_message=message,
        history=history
    )

    messages = [
        {
            "role": "system",
            "content": f"""
You are a business assistant.

REQUIRED RESPONSE LANGUAGE: {response_language}

Write the entire response in {response_language}.
Briefly confirm that the conversation will be transferred
to a human agent.
Do not ask additional questions.
Do not continue solving the user's request.
"""
        },
        *history[-6:],
        {
            "role": "user",
            "content": message
        }
    ]

    payload = {
        "model": OLLAMA_MODEL,
        "messages": messages,
        "stream": False
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

        data = response.json()

    return data["message"]["content"]

def generate_out_of_scope_response(
    message: str,
    history: list[dict]
) -> str:

    language = resolve_response_language(
        latest_message=message,
        history=history
    )

    responses = {
        "Romanian": (
            "Pot ajuta doar cu întrebări și solicitări legate de "
            "serviciile, produsele și suportul oferit de companie."
        ),
        "English": (
            "I can only help with questions and requests related to "
            "the company's services, products, and customer support."
        ),
        "Spanish": (
            "Solo puedo ayudar con preguntas y solicitudes relacionadas con "
            "los servicios, productos y soporte al cliente de la empresa."
        ),
        "French": (
            "Je peux uniquement aider pour les questions et demandes liées "
            "aux services, produits et au support client de l'entreprise."
        ),
        "German": (
            "Ich kann nur bei Fragen und Anliegen zu den Dienstleistungen, "
            "Produkten und dem Kundensupport des Unternehmens helfen."
        ),
        "Italian": (
            "Posso aiutare solo con domande e richieste relative ai servizi, "
            "ai prodotti e all'assistenza clienti dell'azienda."
        ),
    }

    return responses.get(
        language,
        responses["English"]
    )