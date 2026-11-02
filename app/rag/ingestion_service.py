from sqlalchemy.orm import Session

from app.database.models import KnowledgeDocument
from app.rag.chunking import chunk_text
from app.rag.embedding_service import create_embeddings
from app.rag.chroma_service import upsert_chunks

def index_knowledge_document(
        db: Session,
        document_id: int
) -> int:

    document = (
        db.query(KnowledgeDocument)
        .filter(KnowledgeDocument.id == document_id)
        .first()
    )

    if document is None:
        raise ValueError("Knowledge document not found")

    chunks = chunk_text(document.content)

    embeddings = create_embeddings(chunks)

    ids = [
        f"document_{document.id}_chunk_{index}"
        for index in range(len(chunks))
    ]

    metadatas = [
        {
            "document_id": document.id,
            "title": document.title,
            "category": document.category or "",
            "source": document.source or "",
            "chunk_index": index
        }
        for index in range(len(chunks))
    ]

    upsert_chunks(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas
    )

    return len(chunks)