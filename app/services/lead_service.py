import json
import os
import httpx

from sqlalchemy.orm import Session

from app.database.models import Lead
from app.services.language_service import resolve_response_language

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:8b"
)

def extract_lead_data(
        message: str,
        history: list[dict]
) -> dict:

    prompt = f"""
Extract sales lead information from the conversation.

Return only JSON with exactly these fields:

{{
  "name": null,
  "email": null,
  "company": null,
  "service": null,
  "project_details": null,
  "budget": null,
  "timeline": null
}}

Definitions:

name:
- the user's name

email:
- the user's email address

company:
- the company or organization name

service:
- the main product or service the user wants
- examples: chatbot, website, ecommerce store, mobile app

project_details:
- concrete requirements, tasks, functionality, workflows,
  business problems or goals for the requested solution
- do NOT treat generic context such as
  "for my company", "for my online store", or
  "for my business" as sufficient project details
- return null unless the user explains what the solution
  should actually do or what problem it should solve

budget:
- any stated budget, price range or spending limit
- preserve the user's wording

timeline:
- when the user wants the project completed, launched or started
- examples: "next month", "within 2 months", "as soon as possible"

Rules:
- Use only information explicitly provided by the user.
- Do not invent missing information.
- If a value is unknown, use null.
- Extract budget whenever the user mentions an amount of money,
  a price range, or a spending limit.
- Preserve the budget wording as much as possible.
- Examples:
  "bugetul meu este 3000 euro" -> "budget": "3000 euro"
  "pot aloca intre 2000 si 4000 EUR" -> "budget": "2000-4000 EUR"
  "am cam 5000 lei" -> "budget": "5000 lei"
- "service" means the product or service the user is interested in.
- "budget" should preserve the user's wording as much as possible.

Conversation history:
{json.dumps(history[-12:], ensure_ascii=False)}

Latest user message:
{message}
"""
    payload = {
        "model":OLLAMA_MODEL,
        "messages": [
            {
                "role": "user",
                "content": prompt
            }
        ],
        "stream": False,
        "format": "json"
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

    try:
        data = response.json()

        if not isinstance(data, dict):
            return {}

        response_message = data.get("message")

        if not isinstance(response_message, dict):
            return {}

        content = response_message.get("content")

        if not isinstance(content, str):
            return {}

        if len(content) > 40000:
            return {}

        extracted = json.loads(content)

    except (ValueError, RecursionError):
        return {}

    return validate_lead_data(extracted)

def update_lead(
        db: Session,
        contact_id: int,
        lead_data: dict
) -> Lead:

    lead_data = validate_lead_data(lead_data)

    lead = (
        db.query(Lead)
        .filter(Lead.contact_id == contact_id)
        .first()
    )

    if lead is None:
        lead = Lead(
            contact_id=contact_id
        )

        db.add(lead)
        db.flush()

    for field in LEAD_FIELDS:
        value = lead_data.get(field)

        if value is not None:
            setattr(lead, field, value)

    missing_fields = get_missing_lead_fields(lead)

    if not missing_fields:
        lead.status = "qualified"
    else:
        lead.status = "new"

    return lead

LEAD_FIELD_LIMITS = {
    "service": 200,
    "project_details": 4000,
    "company": 200,
    "budget": 200,
    "timeline": 200,
    "name": 150,
    "email": 254
}

LEAD_FIELDS = list(LEAD_FIELD_LIMITS)

def validate_lead_data(data: object) -> dict[str, str]:
    if not isinstance(data, dict):
        return {}

    validated = {}

    for field, max_length in LEAD_FIELD_LIMITS.items():
        value = data.get(field)

        if not isinstance(value, str):
            continue

        value = value.strip()

        if not value:
            continue

        if len(value) > max_length:
            continue

        validated[field] = value

    return validated

def get_missing_lead_fields(lead: Lead) -> list[str]:
    return[
        field
        for field in LEAD_FIELDS
        if getattr(lead, field) is None
    ]

def get_next_lead_field(
        lead: Lead,
        max_attempts: int = 2
) -> str | None:

    attempts = lead.followup_attempts_by_field or {}

    for field in get_missing_lead_fields(lead):
        if attempts.get(field, 0) < max_attempts:
            return field

    return None

def generate_lead_followup(
        lead: Lead,
        latest_message: str,
        history: list[dict],
        field_to_ask: str
) -> str:

    next_field = field_to_ask

    attempts = lead.followup_attempts_by_field or {}

    if (
        next_field not in get_missing_lead_fields(lead)
        or attempts.get(next_field, 0) >= 2
    ):
        return ""

    response_language = resolve_response_language(
        latest_message=latest_message,
        history=history
    )

    prompt = f"""
You are a WhatsApp business assistant qualifying a sales lead.

REQUIRED RESPONSE LANGUAGE: {response_language}

You MUST write the entire response in {response_language}.
Do not use another language.

The next field to ask for is:
{next_field}

Known lead information:
service: {lead.service}
project details: {lead.project_details}
company: {lead.company}
budget: {lead.budget}
timeline: {lead.timeline}
name: {lead.name}
email: {lead.email}

Rules:
- Ask only for the field "{next_field}".
- Ask naturally, as part of a business conversation.
- Do not ask again for information already known.
- Do not mention database fields or technical terminology.
- Do not invent information.
- Do not ask multiple questions.
- Phrase the question naturally for a customer.
- Avoid literal translations of database concepts.
- When asking for company, ask for the company or business the solution is for.
- Do not assume the user works there.

Latest user message:
{latest_message}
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
        "think": False
    }

    with httpx.Client(timeout=260.0) as client:
        response = client.post(
            f"{OLLAMA_BASE_URL}/api/chat",
            json=payload
        )

        response.raise_for_status()

    data = response.json()
    reply = data["message"]["content"].strip()

    if reply:
        attempts = dict(lead.followup_attempts_by_field or {})
        attempts[next_field] = attempts.get(next_field, 0) + 1
        lead.followup_attempts_by_field = attempts

    return reply
