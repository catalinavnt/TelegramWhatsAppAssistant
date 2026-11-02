from app.rag.embedding_service import create_embeddings
from app.rag.chroma_service import collection

def retrieve_relevant_chunks(
        query: str,
        top_k: int = 3,
        max_distance: float | None = None
) -> list[dict]:

    query_embedding = create_embeddings([query])[0]

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=top_k
    )

    documents = results.get("documents", [[]])[0]
    metadatas = results.get("metadatas", [[]])[0]
    distances = results.get("distances", [[]])[0]

    retrieved = []

    for document, metadata, distance in zip(
        documents,
        metadatas,
        distances
    ):
        if max_distance is not None and distance > max_distance:
            continue
        
        retrieved.append(
            {
                "content": document,
                "metadata": metadata,
                "distance": distance
            }
        )

    return retrieved