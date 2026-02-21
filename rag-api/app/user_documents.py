"""
Servicio para gestionar la relación usuario ↔ documento en Supabase.

Tabla `user_documents`:
  - user_id   TEXT  (FK a auth.users)
  - doc_id    TEXT  (ID en ChromaDB)
  - filename  TEXT
  - created_at TIMESTAMPTZ

Regla: 1 documento por usuario. Al subir uno nuevo se elimina el anterior
       tanto de ChromaDB como de la tabla.
"""
from typing import Optional, Dict

from app.supabase_client import get_supabase
from app import services as chroma_services

TABLE = "user_documents"


def get_user_document(user_id: str) -> Optional[Dict]:
    """Retorna el documento actual del usuario o None si no tiene."""
    supabase = get_supabase()
    res = (
        supabase.table(TABLE)
        .select("*")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    if res.data:
        return res.data[0]
    return None


def register_user_document(user_id: str, doc_id: str, filename: str) -> Dict:
    """
    Guarda la relación usuario ↔ documento.
    Si ya tenía uno, lo elimina primero (ChromaDB + tabla).
    """
    supabase = get_supabase()

    # Eliminar documento anterior si existe
    existing = get_user_document(user_id)
    if existing:
        chroma_services.delete_document(existing["doc_id"])
        supabase.table(TABLE).delete().eq("user_id", user_id).execute()

    # Registrar el nuevo
    res = (
        supabase.table(TABLE)
        .insert({"user_id": user_id, "doc_id": doc_id, "filename": filename})
        .execute()
    )
    return res.data[0]


def remove_user_document(user_id: str) -> bool:
    """
    Elimina el documento del usuario (ChromaDB + tabla).
    Retorna True si había documento, False si no tenía ninguno.
    """
    supabase = get_supabase()

    existing = get_user_document(user_id)
    if not existing:
        return False

    chroma_services.delete_document(existing["doc_id"])
    supabase.table(TABLE).delete().eq("user_id", user_id).execute()
    return True
