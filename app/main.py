import os
import httpx
import secrets
import json

from dotenv import load_dotenv
load_dotenv()

from fastapi import  APIRouter, Depends, FastAPI, HTTPException, Request, Query, Header
from fastapi.responses import PlainTextResponse
from fastapi.security import APIKeyHeader

from sqlalchemy.orm import Session
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool

from app.database.database import Base, engine, get_db
from app.schemas.chat import ChatRequest, ChatResponse, HumanMessageRequest
from app.services.chat_service import process_message

from app.database.models import Contact, Conversation, Message
from app.database.models import Lead

from app.database.models import KnowledgeDocument
from app.schemas.knowledge import KnowledgeDocumentCreate

from app.rag.ingestion_service import index_knowledge_document
from app.rag.retrieval_service import retrieve_relevant_chunks
from app.rag.rag_service import answer_with_rag

from app.services.whatsapp_service import (
    send_whatsapp_message
)
from app.services.telegram_service import send_telegram_message

from app.services.telegram_queue_service import (
    store_telegram_update,
    TelegramRateLimitExceeded,
    TelegramQueueFull,
)

Base.metadata.create_all(bind=engine)


app = FastAPI(
    title="Telegram and WhatsApp AI Assistant",
    version="0.2.0"
)

api_key_header = APIKeyHeader(
    name='X-API-Key',
    auto_error=False
)

WHATSAPP_VERIFY_TOKEN = os.getenv(
    "WHATSAPP_VERIFY_TOKEN"
)

WHATSAPP_ENABLED = os.getenv("WHATSAPP_ENABLED", "false").strip().lower() == "true"

whatsapp_router = APIRouter()

def require_admin_api_key(
        x_api_key: str | None = Depends(api_key_header)
):
    expected_key = os.getenv("ADMIN_API_KEY")

    if (
        not expected_key
        or not x_api_key
        or not secrets.compare_digest(
            x_api_key.encode("utf-8"),
            expected_key.encode("utf-8")
        )
    ):
        raise HTTPException(
            status_code=401,
            detail="Unauthorized"
        )

@app.get("/")
def root():
    return {
        "status": "ok",
        "message": "Telegram and WhatsApp AI Assistant API is running"
    }


@app.post(
    "/chat",
    response_model=ChatResponse,
    dependencies=[Depends(require_admin_api_key)]
)
def chat(
    request: ChatRequest,
    db: Session = Depends(get_db)
):
    reply, intent, status = process_message(
        db=db,
        phone=request.phone,
        message=request.message
    )

    return ChatResponse(
        reply=reply,
        intent=intent,
        conversation_status=status
    )

@app.get(
    "/conversations/{phone}",
    dependencies=[Depends(require_admin_api_key)]
)
def get_conversation(
    phone: str,
    db: Session = Depends(get_db)
):
    contact = (
        db.query(Contact)
        .filter(Contact.phone == phone)
        .first()
    )

    if contact is None:
        return {
            "phone": phone,
            "messages": []
        }

    conversation = (
        db.query(Conversation)
        .filter(Conversation.contact_id == contact.id)
        .order_by(Conversation.id.desc())
        .first()
    )

    if conversation is None:
        return {
            "phone": phone,
            "messages": []
        }

    messages = (
        db.query(Message)
        .filter(Message.conversation_id == conversation.id)
        .order_by(Message.id.asc())
        .all()
    )

    return {
        "phone": phone,
        "conversation_id": conversation.id,
        "messages": [
            {
                "role": message.role,
                "content": message.content,
                "created_at": message.created_at
            }
            for message in messages
        ]
    }

@app.post(
    "/conversations/{conversation_id}/resume",
    dependencies=[Depends(require_admin_api_key)]
)
def resume_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    conversation.status = "active"

    db.commit()

    return {
        "conversation_id": conversation.id,
        "status": conversation.status
    }

@app.post(
    "/conversations/{conversation_id}/messages",
    dependencies=[Depends(require_admin_api_key)]
)
def send_human_message(
    conversation_id: int,
    request: HumanMessageRequest,
    db: Session = Depends(get_db)
):
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    if conversation.status != "waiting_for_human":
        raise HTTPException(
            status_code=400,
            detail="Conversation is not waiting for a human agent"
        )

    human_message = Message(
        conversation_id=conversation.id,
        role="human",
        content=request.message
    )

    db.add(human_message)
    db.commit()
    db.refresh(human_message)

    return {
        "message_id": human_message.id,
        "conversation_id": conversation.id,
        "role": human_message.role,
        "content": human_message.content
    }

@app.get(
    "/leads",
    dependencies=[Depends(require_admin_api_key)]
)
def get_leads(
    db: Session = Depends(get_db)
):
    leads = (
        db.query(Lead)
        .order_by(Lead.id.desc())
        .all()
    )

    return [
        {
            "id": lead.id,
            "contact_id": lead.contact_id,
            "name": lead.name,
            "email": lead.email,
            "company": lead.company,
            "service": lead.service,
            "project_details": lead.project_details,
            "timeline": lead.timeline,
            "budget": lead.budget,
            "status": lead.status
        }
        for lead in leads
    ]

@app.post(
    "/knowledge",
    dependencies=[Depends(require_admin_api_key)]
)
def create_knowledge_document(
    request: KnowledgeDocumentCreate,
    db: Session = Depends(get_db)
):
    document = KnowledgeDocument(
        title=request.title,
        content=request.content,
        category=request.category,
        source=request.source
    )

    db.add(document)
    db.commit()
    db.refresh(document)

    return {
        "id": document.id,
        "title": document.title,
        "category": document.category,
        "source": document.source
    }

@app.get(
    "/knowledge",
    dependencies=[Depends(require_admin_api_key)]
)
def get_knowledge_documents(
    db: Session = Depends(get_db)
):
    documents = (
        db.query(KnowledgeDocument)
        .order_by(KnowledgeDocument.id.asc())
        .all()
    )

    return [
        {
            "id": document.id,
            "title": document.title,
            "content": document.content,
            "category": document.category,
            "source": document.source
        }
        for document in documents
    ]

@app.post(
    "/knowledge/{document_id}/index",
    dependencies=[Depends(require_admin_api_key)]
)
def index_document(
    document_id: int,
    db: Session = Depends(get_db)
):
    try:
        chunk_count = index_knowledge_document(
            db=db,
            document_id=document_id
        )

    except ValueError as error:
        raise HTTPException(
            status_code=404,
            detail=str(error)
        )

    return {
        "document_id": document_id,
        "indexed_chunks": chunk_count
    }

@app.get(
    "/rag/search",
    dependencies=[Depends(require_admin_api_key)]
)
def rag_search(
    query: str,
    top_k: int = 3
):
    return {
        "query": query,
        "results": retrieve_relevant_chunks(
            query=query,
            top_k=top_k
        )
    }

@app.get(
    "/rag/answer",
    dependencies=[Depends(require_admin_api_key)]
)
def rag_answer(
    question: str
):
    return {
        "question": question,
        "answer": answer_with_rag(question)
    }

@whatsapp_router.get("/webhook")
def verify_whatsapp_webhook(
    mode: str | None = Query(
        default=None,
        alias="hub.mode"
    ),
    verify_token: str | None = Query(
        default=None,
        alias="hub.verify_token"
    ),
    challenge: str | None = Query(
        default=None,
        alias="hub.challenge"
    )
):
    if (
        mode == "subscribe"
        and verify_token == WHATSAPP_VERIFY_TOKEN
    ):
        return PlainTextResponse(
            content=challenge or "",
            status_code=200
        )

    raise HTTPException(
        status_code=403,
        detail="Webhook verification failed"
    )

@whatsapp_router.post("/webhook")
async def receive_whatsapp_webhook(
    request: Request,
    db: Session = Depends(get_db)
):
    payload = await request.json()

    try:
        entry = payload["entry"][0]
        change = entry["changes"][0]
        value = change["value"]

        messages = value.get("messages")

        if not messages: 
            return {"status": "ignored"}

        incoming = messages[0]

        sender = incoming["from"]

        if incoming.get("type") != "text":
            return {"status": "unsupported_message_type"}

        text = incoming["text"]["body"]

    except (
        KeyError,
        IndexError,
        TypeError
    ):
        return {"status": "ignored"}

    reply, intent, conversation_status = process_message(
        db=db,
        phone=sender,
        message=text
    )

    if reply is not None:
        send_whatsapp_message(
            recipient=sender,
            message=reply
        )

    return {
        "status": "processed",
        "intent": intent,
        "conversation_status": conversation_status
    }

if WHATSAPP_ENABLED:
    app.include_router(whatsapp_router)

@app.post("/telegram/webhook")
async def telegram_webhook(
    request: Request
):
    expected_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")

    received_secret = request.headers.get(
        "X-Telegram-Bot-Api-Secret-Token"
    )

    if (
        not expected_secret
        or not received_secret
        or not secrets.compare_digest(
            received_secret.encode("utf-8"),
            expected_secret.encode("utf-8")
        )
    ):
        raise HTTPException(
            status_code=403,
            detail="Invalid Telegram webhook secret"
        )

    body = bytearray()

    async for chunk in request.stream():
        body.extend(chunk)

        if len(body) > 65536:
            raise HTTPException(
                status_code=413,
                detail="Webhook payload is too large"
            )

    try:
        payload = json.loads(body)

    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(
            status_code=400,
            detail="Invalid JSON payload"
        ) from None

    if not isinstance(payload, dict):
        raise HTTPException(
            status_code=400,
            detail="Invalid webhook payload"
        )

    update_id = payload.get("update_id")

    if type(update_id) is not int or update_id < 0:
        raise HTTPException(
            status_code=400,
            detail="Invalid Telegram update ID"
        )

    incoming_message = payload.get("message")

    if not isinstance(incoming_message, dict):
        return {"status": "ignored"}

    chat = incoming_message.get("chat")

    if not isinstance(chat, dict):
        return {"status": "ignored"}

    if chat.get("type") != "private":
        return {"status": "ignored"}

    chat_id = chat.get("id")
    text = incoming_message.get("text")

    if type(chat_id) is not int:
        raise HTTPException(
            status_code=400,
            detail="Invalid Telegram chat ID"
        )

    if not isinstance(text, str):
        return {"status": "ignored"}

    if not text.strip() or len(text) > 4096:
        return {"status": "ignored"}

    try:
        inserted = await run_in_threadpool(
            store_telegram_update,
            update_id=update_id,
            chat_id=str(chat_id),
            message_text=text
        )

    except TelegramRateLimitExceeded:
        return {"status": "rate_limited"}

    except TelegramQueueFull:
        raise HTTPException(
            status_code=503,
            detail="Message queue is temporarily full"
        ) from None

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Message storage is temporarily unavailable"
        ) from None

    return {
        "status": "queued" if inserted else "duplicate"
    }

@app.post(
    "/telegram/set-webhook",
    dependencies=[Depends(require_admin_api_key)]
)
def set_telegram_webhook():
    bot_token = os.getenv("TELEGRAM_BOT_TOKEN")

    webhook_url = os.getenv("TELEGRAM_WEBHOOK_URL")

    url = (
        f"https://api.telegram.org/"
        f"bot{bot_token}/setWebhook"
    )

    webhook_secret = os.getenv("TELEGRAM_WEBHOOK_SECRET")

    with httpx.Client(timeout=30.0) as client:
        response = client.post(
            url,
            json={
                "url": webhook_url,
                "secret_token": webhook_secret,
                "allowed_updates": ["message"],
                "max_connections": 1,
                "drop_pending_updates": False
            }
        )

        print("TELEGRAM STATUS:", response.status_code)
        print("TELEGRAM RESPONSE:", response.text)

    return response.json()

@app.post(
    "/telegram/conversations/{conversation_id}/messages",
    dependencies=[Depends(require_admin_api_key)]
)
def send_human_telegram_message(
    conversation_id: int,
    request: HumanMessageRequest,
    db: Session = Depends(get_db)
):
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    if conversation.status != "waiting_for_human":
        raise HTTPException(
            status_code=404,
            detail="Conversation is not waiting for a human agent"
        )

    contact = conversation.contact

    if contact is None:
        raise HTTPException(
            status_code=404,
            detail="Contact not found"
        )

    chat_id = int(contact.phone)

    send_telegram_message(
        chat_id=chat_id,
        message=request.message
    )

    human_message = Message(
        conversation_id=conversation.id,
        role="human",
        content=request.message
    )

    db.add(human_message)
    db.commit()
    db.refresh(human_message)

    return {
        "status": "sent",
        "message_id": human_message.id,
        "conversation_id": conversation.id
    }


@app.post(
    "/conversations/{conversation_id}/reset",
    dependencies=[Depends(require_admin_api_key)]
)
def reset_conversation(
    conversation_id: int,
    db: Session = Depends(get_db)
):
    conversation = (
        db.query(Conversation)
        .filter(Conversation.id == conversation_id)
        .first()
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found"
        )

    conversation.status = "closed"
    db.commit()

    return {
        "status": "reset"
    }
