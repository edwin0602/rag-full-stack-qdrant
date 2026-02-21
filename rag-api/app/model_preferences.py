"""
Servicio para gestionar preferencias de modelo y API keys por usuario.

Tablas en Supabase:
  - user_model_preferences: proveedor y modelo preferido del usuario
  - user_api_keys: API keys cifradas por proveedor

Las API keys se cifran con Fernet (clave simétrica) antes de guardar en Supabase.
La ENCRYPTION_KEY debe estar en el .env y NUNCA cambiar (o las keys guardadas
quedarán indescifrables).
"""
from __future__ import annotations

from typing import Optional
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException

from app.supabase_client import get_supabase
from app.config import settings

PREFS_TABLE = "user_model_preferences"
KEYS_TABLE  = "user_api_keys"


# ── Cifrado ───────────────────────────────────────────────────────────────────

def _fernet() -> Fernet:
    if not settings.ENCRYPTION_KEY:
        raise RuntimeError("Falta ENCRYPTION_KEY en el .env")
    return Fernet(settings.ENCRYPTION_KEY.encode())


def _encrypt(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def _decrypt(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        raise HTTPException(
            status_code=500,
            detail="No se pudo descifrar la API key. La ENCRYPTION_KEY puede haber cambiado.",
        )


# ── Preferencias de modelo ────────────────────────────────────────────────────

def get_user_preferences(user_id: str) -> Optional[dict]:
    """Retorna {provider, model} o None si el usuario nunca configuró preferencias."""
    supabase = get_supabase()
    res = (
        supabase.table(PREFS_TABLE)
        .select("provider, model")
        .eq("user_id", user_id)
        .limit(1)
        .execute()
    )
    return res.data[0] if res.data else None


def upsert_user_preferences(user_id: str, provider: str, model: str) -> dict:
    """Guarda o actualiza el proveedor y modelo preferido del usuario."""
    supabase = get_supabase()
    res = (
        supabase.table(PREFS_TABLE)
        .upsert(
            {"user_id": user_id, "provider": provider, "model": model},
            on_conflict="user_id",
        )
        .execute()
    )
    return res.data[0]


# ── API Keys ──────────────────────────────────────────────────────────────────

def save_api_key(user_id: str, provider: str, api_key: str) -> None:
    """Cifra y guarda la API key del usuario para un proveedor."""
    supabase = get_supabase()
    encrypted = _encrypt(api_key)
    supabase.table(KEYS_TABLE).upsert(
        {"user_id": user_id, "provider": provider, "encrypted_key": encrypted},
        on_conflict="user_id, provider",
    ).execute()


def get_api_key(user_id: str, provider: str) -> Optional[str]:
    """Recupera y descifra la API key del usuario para un proveedor. None si no existe."""
    if provider == "ollama":
        return None  # Ollama no necesita key

    supabase = get_supabase()
    res = (
        supabase.table(KEYS_TABLE)
        .select("encrypted_key")
        .eq("user_id", user_id)
        .eq("provider", provider)
        .limit(1)
        .execute()
    )
    if not res.data:
        return None
    return _decrypt(res.data[0]["encrypted_key"])


def delete_api_key(user_id: str, provider: str) -> bool:
    """Elimina la API key de un proveedor. Retorna True si existía."""
    supabase = get_supabase()
    res = (
        supabase.table(KEYS_TABLE)
        .select("id")
        .eq("user_id", user_id)
        .eq("provider", provider)
        .execute()
    )
    if not res.data:
        return False
    supabase.table(KEYS_TABLE).delete().eq("user_id", user_id).eq("provider", provider).execute()
    return True


def list_configured_providers(user_id: str) -> list[str]:
    """Lista los proveedores que el usuario ya tiene configurados (con API key)."""
    supabase = get_supabase()
    res = (
        supabase.table(KEYS_TABLE)
        .select("provider")
        .eq("user_id", user_id)
        .execute()
    )
    configured = [r["provider"] for r in res.data]
    # Ollama siempre está disponible (no necesita key)
    if "ollama" not in configured:
        configured.append("ollama")
    return configured
