from pydantic import BaseModel


class KnowledgeDocumentCreate(BaseModel):
    title: str
    content: str
    category: str | None = None
    source: str | None = None