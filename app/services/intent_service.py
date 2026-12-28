import json
import httpx
import os

OLLAMA_BASE_URL = os.getenv(
    "OLLAMA_BASE_URL",
    "http://localhost:11434"
)

OLLAMA_MODEL = os.getenv(
    "OLLAMA_MODEL",
    "qwen3:8b"
)

VALID_INTENTS = {
    "general",
    "knowledge",
    "lead",
    "human_agent",
    "out_of_scope",
}


def detect_intent(
    message: str,
    history: list[dict]
) -> str:

    recent_history = history[-6:]

    system_prompt = f"""
You are an intent classifier for a business WhatsApp assistant.

Decide whether the user is asking about a service or requesting it.

Use knowledge when the user asks whether the business offers,
provides, or builds something. Apply this rule even when the
question is addressed directly to the business.

Use lead when the user expresses a need for a project or asks
for a quote, proposal, estimate, or consultation.

Classify the user's latest message by MEANING, not by keywords.

Return exactly one intent.

Important distinction:

Classify based on what the user wants from THIS ASSISTANT versus what they
want from THE BUSINESS.

If the user asks the assistant itself to create, write, build, calculate,
translate, research, code, script, automate, or otherwise perform a task,
classify as out_of_scope unless that task is explicitly part of the
company's customer-support functionality.

A lead means the user wants the BUSINESS to provide a product or service,
not that they want the assistant itself to perform an arbitrary task.

Classification priority:

1. human_agent
2. knowledge
3. lead
4. general
5. out_of_scope

Use "general" ONLY for brief conversational messages that are still appropriate
for interaction with the business assistant and that do not fit
human_agent, lead, knowledge, or out_of_scope

general
- greetings
- thanks
- acknowledgements
- brief conversational messages that support the business interaction
- unrelated personal statements are out_of_scope, even when
  they contain no question or explicit request
- acknowledging a previous response does not inherit its topic;
  a simple acknowledgement may still be general

Do NOT classify as general if the user asks the assistant to create,
explain, solve, write, translate, roleplay, tell, generate, or perform
something unrelated to the business.

knowledge
- the user is asking for information about the business
- products, services, capabilities, prices, availability,
  policies, opening hours, delivery, support, etc.
- Questions about the business and its offerings are knowledge,
  even when the user has already expressed interest in buying.
- use this intent whenever answering correctly requires information
  from the company's knowledge base

lead
- the user has a concrete commercial need and wants the BUSINESS
  to provide, build, implement, or deliver a product or service
- quote, proposal, consultation, estimate, or project requests are lead
- asking THIS ASSISTANT to perform a general task is not lead
- classify by commercial intent toward the business, not by wording like
  "I want" or "I need"

out_of_scope
- any request that is unrelated to the business, its products,
  services, customers, support, or commercial activity
- any unrelated task the user asks the assistant to perform
- storytelling
- creative writing
- coding
- homework
- general knowledge
- roleplay
- unrelated translation
- advice unrelated to the business

If the message is not business-related and is more than a simple
greeting, acknowledgement, or thanks, classify it as out_of_scope.

human_agent
- user explicitly wants to speak with a human,
  employee, representative or support agent

The user's language does not matter.
Classify semantically across languages.

If conversation context changes the meaning of the latest message,
use that context.

Return JSON only.
"""
    
    user_prompt = f"""
Conversation history:
{json.dumps(recent_history, ensure_ascii=False)}

Latest user message:
{message}

Return a JSON object containing only the key "intent".
Its value must be one of:
general, knowledge, lead, human_agent, out_of_scope.
Choose the value that matches the latest message.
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
        "format": "json",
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

    try:
        data = response.json()

        result = json.loads(
            data["message"]["content"]
        )

        print("RAW INTENT RESPONSE:", data["message"]["content"])

        if not isinstance(result, dict):
            return "out_of_scope"

        intent = result.get("intent")

        if intent in VALID_INTENTS:
            return intent

    except (
        json.JSONDecodeError,
        KeyError,
        TypeError
    ):
        pass

    return "out_of_scope"