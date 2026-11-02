from sqlalchemy.orm import Session

from app.database.models import Contact, Conversation, Message, Lead
from app.services.ollama_service import (
    generate_response, 
    generate_human_agent_response,
    generate_out_of_scope_response
)
from app.services.intent_service import detect_intent
from app.services.lead_service import (
    extract_lead_data,
    update_lead,
    generate_lead_followup,
    get_next_lead_field
)
from app.rag.rag_service import answer_with_rag


def process_message(
    db: Session,
    phone: str,
    message: str,
    auto_commit: bool = True
) -> tuple[str | None, str | None, str]:

    try:
        contact = (
            db.query(Contact)
            .filter(Contact.phone == phone)
            .first()
        )

        if contact is None:
            contact = Contact(phone=phone)
            db.add(contact)
            db.flush()

        conversation = (
            db.query(Conversation)
            .filter(Conversation.contact_id == contact.id)
            .order_by(Conversation.id.desc())
            .first()
        )

        if conversation is None:
            conversation = Conversation(
                contact_id=contact.id
            )

            db.add(conversation)
            db.flush()

        history = (
            db.query(Message)
            .filter(
                Message.conversation_id == conversation.id
            )
            .order_by(Message.id.asc())
            .all()
        )

        history_for_llm = [
            {
                "role": saved_message.role,
                "content": saved_message.content
            }
            for saved_message in history
        ]

        user_message = Message(
            conversation_id=conversation.id,
            role="user",
            content=message
        )

        db.add(user_message)
        db.flush()

        if conversation.status == "waiting_for_human":
            if auto_commit:
                db.commit()
            else:
                db.flush()

            return None, None, conversation.status

        intent = detect_intent(
            message=message,
            history=history_for_llm
        )

        print("FINAL INTENT:", intent)

        existing_lead = (
            db.query(Lead)
            .filter(Lead.contact_id == contact.id)
            .first()
        )

        lead = existing_lead

        if intent == "lead" or existing_lead is not None:
            lead_data = extract_lead_data(
                message=message,
                history=history_for_llm
            )

            lead = update_lead(
                db=db,
                contact_id=contact.id,
                lead_data=lead_data
            )

        messages_for_llm = [
            *history_for_llm,
            {
                "role": "user",
                "content": message
            }
        ]

        if intent == "human_agent":
            reply = generate_human_agent_response(
                message=message,
                history=history_for_llm
            )

            conversation.status = "waiting_for_human"

        elif intent == "out_of_scope":
            reply = generate_out_of_scope_response(
                message=message,
                history=history_for_llm
            )

        elif intent == "general":
            reply = generate_response(
                messages_for_llm
            )

        elif lead is not None and lead.status != "qualified":
            field_to_ask = get_next_lead_field(lead)

            if field_to_ask is not None:
                reply = generate_lead_followup(
                    lead=lead,
                    latest_message=message,
                    history=history_for_llm,
                    field_to_ask=field_to_ask
                )
            else:
                reply = generate_response(
                    messages_for_llm
                )

        elif intent == "knowledge":
            reply = answer_with_rag(
                question=message
            )

        else:
            reply = generate_response(
                messages_for_llm
            )

        assistant_message = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=reply
        )

        db.add(assistant_message)

        if auto_commit:
            db.commit()
        else:
            db.flush()

        return reply, intent, conversation.status

    except Exception:
        db.rollback()
        raise