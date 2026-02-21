"""
Capa de servicios — ahora usa Qdrant en lugar de ChromaDB.

Qdrant almacena vectores en una "collection" con:
  - vector: embedding de 768 dims (nomic-embed-text)
  - payload: { doc_id, filename, chunk_index, user_id, text }

Se usa un punto por chunk. El ID del punto es un UUID v5 determinista
basado en doc_id + chunk_index para garantizar idempotencia.
"""
from __future__ import annotations

import uuid
from functools import lru_cache
from typing import List, Dict, Any, Optional

import requests
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance, VectorParams,
    PointStruct, Filter, FieldCondition, MatchValue,
    ScoredPoint,
)

from app.config import settings

# Dimensión del modelo nomic-embed-text
EMBEDDING_DIM = 768


# ── Qdrant client (singleton) ─────────────────────────────────────────────────

@lru_cache(maxsize=1)
def get_qdrant() -> QdrantClient:
    kwargs: dict = {"url": settings.QDRANT_URL, "timeout": 30}
    if settings.QDRANT_API_KEY:
        kwargs["api_key"] = settings.QDRANT_API_KEY
    return QdrantClient(**kwargs)


def ensure_collection() -> None:
    """Crea la colección en Qdrant si no existe."""
    client = get_qdrant()
    existing = [c.name for c in client.get_collections().collections]
    if settings.QDRANT_COLLECTION not in existing:
        client.create_collection(
            collection_name=settings.QDRANT_COLLECTION,
            vectors_config=VectorParams(size=EMBEDDING_DIM, distance=Distance.COSINE),
        )


def check_qdrant_available() -> bool:
    try:
        r = requests.get(f"{settings.QDRANT_URL}/healthz", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# ── Ollama helpers ────────────────────────────────────────────────────────────

def get_embedding(text: str) -> List[float]:
    response = requests.post(
        f"{settings.OLLAMA_BASE_URL}/api/embeddings",
        json={"model": settings.EMBEDDING_MODEL, "prompt": text},
        timeout=60,
    )
    response.raise_for_status()
    return response.json()["embedding"]


def get_embeddings_batch(texts: List[str]) -> List[List[float]]:
    return [get_embedding(t) for t in texts]


def check_ollama_available() -> bool:
    try:
        r = requests.get(f"{settings.OLLAMA_BASE_URL}/api/tags", timeout=5)
        return r.status_code == 200
    except Exception:
        return False


# ── Text splitting ────────────────────────────────────────────────────────────

def split_text(text: str, chunk_size: int = None, overlap: int = None) -> List[str]:
    chunk_size = chunk_size or settings.CHUNK_SIZE
    overlap    = overlap    or settings.CHUNK_OVERLAP
    chunks, start = [], 0
    while start < len(text):
        chunk = text[start:start + chunk_size]
        if chunk.strip():
            chunks.append(chunk.strip())
        start += chunk_size - overlap
    return chunks


# ── Helpers internos ──────────────────────────────────────────────────────────

def _chunk_point_id(doc_id: str, chunk_index: int) -> str:
    """UUID v5 determinista — permite re-indexar sin duplicados."""
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{doc_id}::{chunk_index}"))


def _doc_filter(doc_id: str) -> Filter:
    return Filter(must=[FieldCondition(key="doc_id", match=MatchValue(value=doc_id))])


# ── Document storage ──────────────────────────────────────────────────────────

def store_document_chunks(
    chunks: List[str],
    doc_id: str,
    filename: str,
    metadata_extra: Dict[str, Any] = None,
) -> int:
    ensure_collection()
    client = get_qdrant()
    embeddings = get_embeddings_batch(chunks)

    points = [
        PointStruct(
            id=_chunk_point_id(doc_id, i),
            vector=embeddings[i],
            payload={
                "doc_id":      doc_id,
                "filename":    filename,
                "chunk_index": i,
                "text":        chunks[i],
                **(metadata_extra or {}),
            },
        )
        for i in range(len(chunks))
    ]

    # Upsert en lotes de 100 para documentos grandes
    batch_size = 100
    for start in range(0, len(points), batch_size):
        client.upsert(
            collection_name=settings.QDRANT_COLLECTION,
            points=points[start:start + batch_size],
        )

    return len(chunks)


def query_documents(
    question: str,
    top_k: int = None,
    doc_id: Optional[str] = None,
) -> List[Dict]:
    ensure_collection()
    client   = get_qdrant()
    top_k    = top_k or settings.TOP_K_RESULTS
    embedding = get_embedding(question)

    results: List[ScoredPoint] = client.search(
        collection_name=settings.QDRANT_COLLECTION,
        query_vector=embedding,
        limit=top_k,
        query_filter=_doc_filter(doc_id) if doc_id else None,
        with_payload=True,
    )

    return [
        {
            "text":     r.payload.get("text", ""),
            "metadata": {
                "doc_id":      r.payload.get("doc_id"),
                "filename":    r.payload.get("filename"),
                "chunk_index": r.payload.get("chunk_index"),
                "user_id":     r.payload.get("user_id"),
            },
            "score": r.score,
        }
        for r in results
    ]


def delete_document(doc_id: str) -> int:
    ensure_collection()
    client = get_qdrant()

    # Contar primero
    scroll, _ = client.scroll(
        collection_name=settings.QDRANT_COLLECTION,
        scroll_filter=_doc_filter(doc_id),
        limit=10_000,
        with_payload=False,
        with_vectors=False,
    )
    count = len(scroll)

    if count:
        client.delete(
            collection_name=settings.QDRANT_COLLECTION,
            points_selector=_doc_filter(doc_id),
        )

    return count
