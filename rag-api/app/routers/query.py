from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional, List

from app import services
from app.config import settings
from app.supabase_client import get_current_user
from app.user_documents import get_user_document
from app.model_preferences import get_user_preferences, get_api_key
from app.llm_providers import generate_with_provider, DEFAULT_MODELS
from app.token_tracking import record_usage

router = APIRouter()


class QueryRequest(BaseModel):
    question: str = Field(..., description="Pregunta sobre tu documento", min_length=3)
    top_k: Optional[int] = Field(None, description="Número de chunks a recuperar", ge=1, le=20)
    provider_override: Optional[str] = Field(None, description="Proveedor a usar en esta consulta")
    model_override: Optional[str]    = Field(None, description="Modelo a usar en esta consulta")
    model_config = {"json_schema_extra": {"example": {"question": "¿De qué trata el documento?"}}}


class SourceChunk(BaseModel):
    text: str
    filename: str
    chunk_index: int
    score: float


class TokenUsage(BaseModel):
    input_tokens: int
    output_tokens: int
    total_tokens: int
    cost_usd: float


class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: List[SourceChunk]
    provider: str
    model_used: str
    document_filename: str
    usage: TokenUsage       # ← nuevo


def build_prompt(question: str, context_chunks: list) -> str:
    context = "\n\n---\n\n".join(
        f"[chunk {c['metadata'].get('chunk_index', '?')}]\n{c['text']}"
        for c in context_chunks
    )
    return f"""Eres un asistente experto que responde preguntas basándote ÚNICAMENTE en el contexto proporcionado.
Si la información no está en el contexto, indica claramente que no tienes esa información.
Responde siempre en el mismo idioma que la pregunta.

CONTEXTO:
{context}

PREGUNTA: {question}

RESPUESTA:"""


@router.post("/", response_model=QueryResponse, summary="Hacer una pregunta (RAG)")
def query(
    request: QueryRequest,
    current_user: dict = Depends(get_current_user),
):
    user_id = current_user["user_id"]

    user_doc = get_user_document(user_id)
    if not user_doc:
        raise HTTPException(status_code=404, detail="No tienes ningún documento activo.")

    # Resolver proveedor y modelo
    if request.provider_override:
        provider = request.provider_override.lower()
        model = request.model_override or DEFAULT_MODELS.get(provider, "")
    else:
        prefs = get_user_preferences(user_id)
        provider = prefs["provider"] if prefs else "ollama"
        model    = prefs["model"]    if prefs else DEFAULT_MODELS["ollama"]

    api_key = get_api_key(user_id, provider)

    chunks = services.query_documents(
        question=request.question,
        top_k=request.top_k or settings.TOP_K_RESULTS,
        doc_id=user_doc["doc_id"],
    )
    if not chunks:
        raise HTTPException(status_code=404, detail="No se encontraron fragmentos relevantes.")

    prompt = build_prompt(request.question, chunks)
    result = generate_with_provider(prompt=prompt, provider=provider, model=model, api_key=api_key)

    # Registrar uso (async-safe: falla silenciosamente para no interrumpir la respuesta)
    try:
        record_usage(
            user_id=user_id, provider=provider, model=model,
            input_tokens=result.input_tokens, output_tokens=result.output_tokens,
            cost_usd=result.cost_usd,
        )
    except Exception:
        pass

    sources = [
        SourceChunk(
            text=c["text"][:300] + ("..." if len(c["text"]) > 300 else ""),
            filename=c["metadata"].get("filename", "desconocido"),
            chunk_index=c["metadata"].get("chunk_index", 0),
            score=round(c["score"], 4),
        )
        for c in chunks
    ]

    return QueryResponse(
        question=request.question,
        answer=result.text,
        sources=sources,
        provider=provider,
        model_used=model,
        document_filename=user_doc["filename"],
        usage=TokenUsage(
            input_tokens=result.input_tokens,
            output_tokens=result.output_tokens,
            total_tokens=result.input_tokens + result.output_tokens,
            cost_usd=round(result.cost_usd, 6),
        ),
    )


@router.post("/search", summary="Solo buscar chunks (sin LLM)")
def search_only(request: QueryRequest, current_user: dict = Depends(get_current_user)):
    user_id = current_user["user_id"]
    user_doc = get_user_document(user_id)
    if not user_doc:
        raise HTTPException(status_code=404, detail="No tienes ningún documento activo.")

    chunks = services.query_documents(
        question=request.question,
        top_k=request.top_k or settings.TOP_K_RESULTS,
        doc_id=user_doc["doc_id"],
    )
    return {
        "question": request.question,
        "document_filename": user_doc["filename"],
        "chunks_found": len(chunks),
        "results": [
            {"text": c["text"], "chunk_index": c["metadata"].get("chunk_index"), "similarity_score": round(c["score"], 4)}
            for c in chunks
        ],
    }
