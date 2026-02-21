import os
import uuid
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, HTTPException, Query, Depends
from pydantic import BaseModel
from typing import Optional

from app.config import settings
from app import services
from app.supabase_client import get_current_user
from app.user_documents import (
    get_user_document,
    register_user_document,
    remove_user_document,
)

router = APIRouter()

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

SUPPORTED_EXTENSIONS = {".txt", ".md", ".py", ".html", ".csv", ".json", ".pdf"}


# ── Schemas ──────────────────────────────────────────────────────────────────

class UploadResponse(BaseModel):
    doc_id: str
    filename: str
    chunks_stored: int
    replaced: bool
    message: str


class DocumentInfo(BaseModel):
    doc_id: str
    filename: str
    user_id: str


class DeleteResponse(BaseModel):
    message: str


# ── Helpers ───────────────────────────────────────────────────────────────────

def extract_text(file_path: str, filename: str) -> str:
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        try:
            import pypdf
            reader = pypdf.PdfReader(file_path)
            return "\n".join(p.extract_text() or "" for p in reader.pages)
        except ImportError:
            raise HTTPException(
                status_code=422,
                detail="Para procesar PDFs instala: pip install pypdf",
            )

    if ext in SUPPORTED_EXTENSIONS:
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            return f.read()

    raise HTTPException(
        status_code=422,
        detail=f"Formato '{ext}' no soportado. Usa: .txt, .md, .pdf, .py, .html, .csv, .json",
    )


# ── Routes ────────────────────────────────────────────────────────────────────

@router.post("/upload", response_model=UploadResponse, summary="Subir documento")
async def upload_document(
    file: UploadFile = File(..., description="Archivo a indexar (txt, md, pdf, etc.)"),
    chunk_size: Optional[int] = Query(None, description="Tamaño del chunk en caracteres"),
    chunk_overlap: Optional[int] = Query(None, description="Overlap entre chunks"),
    current_user: dict = Depends(get_current_user),
):
    """
    Sube e indexa un documento para el usuario autenticado.

    - Si ya tenía un documento **se reemplaza automáticamente**.
    - Cada usuario solo puede tener **un documento activo** a la vez.
    - Requiere `Authorization: Bearer <token>`.
    """
    if not services.check_ollama_available():
        raise HTTPException(
            status_code=503,
            detail="Ollama no está disponible. Asegúrate de que esté corriendo.",
        )

    user_id = current_user["user_id"]
    existing = get_user_document(user_id)
    replaced = existing is not None

    # Validate size
    content = await file.read()
    size_mb = len(content) / (1024 * 1024)
    if size_mb > settings.MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"Archivo demasiado grande ({size_mb:.1f} MB). Máximo: {settings.MAX_FILE_SIZE_MB} MB",
        )

    # Validate extension
    ext = Path(file.filename).suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise HTTPException(
            status_code=422,
            detail=f"Formato '{ext}' no soportado. Usa: .txt, .md, .pdf, .py, .html, .csv, .json",
        )

    # Save file
    doc_id = str(uuid.uuid4())
    save_path = os.path.join(settings.UPLOAD_DIR, f"{doc_id}_{file.filename}")
    with open(save_path, "wb") as f:
        f.write(content)

    # Extract text
    text = extract_text(save_path, file.filename)
    if not text.strip():
        os.remove(save_path)
        raise HTTPException(status_code=422, detail="No se pudo extraer texto del documento.")

    chunks = services.split_text(text, chunk_size, chunk_overlap)
    if not chunks:
        os.remove(save_path)
        raise HTTPException(status_code=422, detail="El documento está vacío o no pudo procesarse.")

    # Store in ChromaDB with user_id in metadata
    stored = services.store_document_chunks(
        chunks=chunks,
        doc_id=doc_id,
        filename=file.filename,
        metadata_extra={"user_id": user_id},
    )

    # Register in Supabase (deletes previous doc automatically)
    register_user_document(user_id=user_id, doc_id=doc_id, filename=file.filename)

    msg = (
        f"Documento reemplazado y reindexado en {stored} chunks."
        if replaced
        else f"Documento indexado exitosamente en {stored} chunks."
    )

    return UploadResponse(
        doc_id=doc_id,
        filename=file.filename,
        chunks_stored=stored,
        replaced=replaced,
        message=msg,
    )


@router.get("/me", response_model=DocumentInfo, summary="Mi documento actual")
def my_document(current_user: dict = Depends(get_current_user)):
    """
    Devuelve el documento activo del usuario autenticado.
    Retorna 404 si aún no ha subido ninguno.
    """
    user_id = current_user["user_id"]
    doc = get_user_document(user_id)
    if not doc:
        raise HTTPException(
            status_code=404,
            detail="No tienes ningún documento activo. Sube uno con POST /documents/upload",
        )
    return DocumentInfo(doc_id=doc["doc_id"], filename=doc["filename"], user_id=user_id)


@router.delete("/me", response_model=DeleteResponse, summary="Eliminar mi documento")
def delete_my_document(current_user: dict = Depends(get_current_user)):
    """
    Elimina el documento activo del usuario autenticado de ChromaDB y Supabase.
    """
    user_id = current_user["user_id"]
    deleted = remove_user_document(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="No tienes ningún documento activo.")
    return DeleteResponse(message="Documento eliminado correctamente.")
