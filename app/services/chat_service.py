from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.models import Contact, Conversation, Lead, Message
from app.rag.rag_service import answer_with_rag
from app.services.intent_service import detect_intent
from app.services.lead_service import (
    LEAD_FIELDS,
    apply_lead_data,
    extract_lead_data,
    generate_lead_followup,
    get_next_lead_field,
)
from app.services.ollama_service import (
    generate_human_agent_response,
    generate_out_of_scope_response,
    generate_response,
)


@dataclass
class ChatState:
    contact_id: int | None
    conversation_id: int | None
    status: str
    history: list[dict[str, str]]
    last_message_id: int | None
    lead_id: int | None
    lead_values: dict | None


def read_chat_state(db: Session, phone: str) -> ChatState:
    contact = db.query(Contact).filter(Contact.phone == phone).first()
    if contact is None:
        return ChatState(None, None, "active", [], None, None, None)

    conversation = (
        db.query(Conversation)
        .filter(Conversation.contact_id == contact.id)
        .order_by(Conversation.id.desc())
        .first()
    )
    messages = []
    if conversation is not None and conversation.status != "closed":
        messages = (
            db.query(Message)
            .filter(Message.conversation_id == conversation.id)
            .order_by(Message.id.asc())
            .all()
        )

    lead = db.query(Lead).filter(Lead.contact_id == contact.id).first()
    lead_values = None
    if lead is not None:
        lead_values = {field: getattr(lead, field) for field in LEAD_FIELDS}
        lead_values["status"] = lead.status
        lead_values["followup_attempts_by_field"] = dict(lead.followup_attempts_by_field or {})

    return ChatState(
        contact_id=contact.id,
        conversation_id=conversation.id if conversation else None,
        status=conversation.status if conversation else "active",
        history=[{"role": msg.role, "content": msg.content} for msg in messages],
        last_message_id=messages[-1].id if messages else None,
        lead_id=lead.id if lead else None,
        lead_values=lead_values,
    )


def plan_reply(
    state: ChatState, message: str
) -> tuple[str | None, str | None, str, Lead | None]:
    if state.status == "waiting_for_human":
        return None, None, state.status, None

    history = state.history
    intent = detect_intent(message=message, history=history)
    status = "active" if state.status == "closed" else state.status

    if intent == "knowledge":
        reply = answer_with_rag(question=message)
        return reply, intent, status, None

    lead = None
    if intent == "lead" or state.lead_values is not None:
        lead = Lead(**(state.lead_values or {}))
        lead_data = extract_lead_data(message=message, history=history)
        apply_lead_data(lead, lead_data)

    messages = [*history, {"role": "user", "content": message}]
    if intent == "human_agent":
        reply = generate_human_agent_response(message=message, history=history)
        status = "waiting_for_human"
    elif intent == "out_of_scope":
        reply = generate_out_of_scope_response(message=message, history=history)
    elif intent == "general":
        reply = generate_response(messages)
    elif lead is not None and lead.status != "qualified":
        field_to_ask = get_next_lead_field(lead)
        if field_to_ask is None:
            reply = generate_response(messages)
        else:
            reply = generate_lead_followup(
                lead=lead,
                latest_message=message,
                history=history,
                field_to_ask=field_to_ask,
            )
    else:
        reply = generate_response(messages)

    return reply, intent, status, lead


def process_message(
    db: Session,
    phone: str,
    message: str,
    auto_commit: bool = True,
) -> tuple[str | None, str | None, str]:
    try:
        for _ in range(2):
            state = read_chat_state(db, phone)
            db.rollback()
            reply, intent, status, planned_lead = plan_reply(state, message)

            db.execute(text("BEGIN IMMEDIATE"))
            if read_chat_state(db, phone) == state:
                break
            db.rollback()
        else:
            raise RuntimeError("Conversation changed while preparing the reply")

        contact_id = state.contact_id
        if contact_id is None:
            contact = Contact(phone=phone)
            db.add(contact)
            db.flush()
            contact_id = contact.id

        if state.conversation_id is None or state.status == "closed":
            conversation = Conversation(contact_id=contact_id, status=status)
            db.add(conversation)
            db.flush()
        else:
            conversation = db.get(Conversation, state.conversation_id)
            conversation.status = status

        db.add(Message(conversation_id=conversation.id, role="user", content=message))
        if reply is not None:
            db.add(Message(conversation_id=conversation.id, role="assistant", content=reply))

        if planned_lead is not None:
            if state.lead_id is None:
                planned_lead.contact_id = contact_id
                db.add(planned_lead)
            else:
                lead = db.get(Lead, state.lead_id)
                for field in LEAD_FIELDS:
                    setattr(lead, field, getattr(planned_lead, field))
                lead.status = planned_lead.status
                lead.followup_attempts_by_field = planned_lead.followup_attempts_by_field or {}

        if auto_commit:
            db.commit()
        else:
            db.flush()
        return reply, intent, status

    except Exception:
        db.rollback()
        raise