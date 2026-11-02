from pydantic import BaseModel


class ChatRequest(BaseModel):
    phone: str
    message: str


class ChatResponse(BaseModel):
    reply: str | None
    intent: str | None
    conversation_status: str


class HumanMessageRequest(BaseModel):
    message:str