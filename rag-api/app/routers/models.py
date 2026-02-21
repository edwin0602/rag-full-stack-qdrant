from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field
from typing import Optional

from app.supabase_client import get_current_user
from app.llm_providers import PROVIDER_MODELS, DEFAULT_MODELS, validate_model_for_provider
from app.model_preferences import (
    get_user_preferences,
    upsert_user_preferences,
    save_api_key,
    get_api_key,
    delete_api_key,
    list_configured_providers,
)

router = APIRouter()

SUPPORTED_PROVIDERS = list(PROVIDER_MODELS.keys())


# ── Schemas ──────────────────────────────────────────────────────────────────

class ModelPreferenceRequest(BaseModel):
    provider: str = Field(..., description="Proveedor: anthropic | google | openai | ollama")
    model: str    = Field(..., description="ID del modelo (ej: claude-sonnet-4-5, gpt-4o-mini)")

    model_config = {
        "json_schema_extra": {
            "example": {"provider": "anthropic", "model": "claude-sonnet-4-5"}
        }
    }


class ModelPreferenceResponse(BaseModel):
    provider: str
    model: str
    is_configured: bool  # True si tiene API key guardada (o es Ollama)


class ApiKeyRequest(BaseModel):
    provider: str = Field(..., description="Proveedor al que pertenece la key")
    api_key: str  = Field(..., description="API key del proveedor", min_length=10)

    model_config = {
        "json_schema_extra": {
            "example": {"provider": "anthropic", "api_key": "sk-ant-api03-..."}
        }
    }


class ApiKeyStatus(BaseModel):
    provider: str
    configured: bool
    hint: str   # Dónde obtener la key si no está configurada


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/providers", summary="Listar proveedores y modelos disponibles")
def list_providers():
    """
    Devuelve el catálogo completo de proveedores y modelos soportados.
    No requiere autenticación.
    """
    return {
        "providers": [
            {
                "id": provider,
                "models": models,
                "default_model": DEFAULT_MODELS[provider],
                "requires_api_key": provider != "ollama",
            }
            for provider, models in PROVIDER_MODELS.items()
        ]
    }


@router.get("/preference", response_model=ModelPreferenceResponse,
            summary="Ver mi modelo preferido")
def get_preference(current_user: dict = Depends(get_current_user)):
    """
    Devuelve el proveedor y modelo actualmente configurado para el usuario.
    Si nunca lo configuró, devuelve Ollama + llama3 como default.
    """
    user_id = current_user["user_id"]
    prefs = get_user_preferences(user_id)

    if not prefs:
        # Default: Ollama (no requiere API key)
        provider, model = "ollama", DEFAULT_MODELS["ollama"]
    else:
        provider, model = prefs["provider"], prefs["model"]

    configured_providers = list_configured_providers(user_id)
    is_configured = provider in configured_providers

    return ModelPreferenceResponse(
        provider=provider,
        model=model,
        is_configured=is_configured,
    )


@router.put("/preference", response_model=ModelPreferenceResponse,
            summary="Cambiar mi modelo preferido")
def set_preference(
    body: ModelPreferenceRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Cambia el proveedor y modelo que el usuario usará en sus consultas RAG.

    - El cambio es persistente entre sesiones.
    - Si el proveedor requiere API key y no está configurada, se guarda igual
      pero las consultas fallarán hasta que la agregues con `PUT /models/keys`.
    """
    provider = body.provider.lower()

    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=422,
            detail=f"Proveedor '{provider}' no soportado. Usa: {', '.join(SUPPORTED_PROVIDERS)}",
        )

    validate_model_for_provider(provider, body.model)

    user_id = current_user["user_id"]
    upsert_user_preferences(user_id, provider, body.model)

    configured_providers = list_configured_providers(user_id)
    is_configured = provider in configured_providers

    return ModelPreferenceResponse(
        provider=provider,
        model=body.model,
        is_configured=is_configured,
    )


@router.get("/keys", summary="Ver estado de mis API keys")
def get_keys_status(current_user: dict = Depends(get_current_user)):
    """
    Muestra qué proveedores tienen API key configurada.
    Las keys en sí **nunca** se devuelven, solo si están configuradas o no.
    """
    user_id = current_user["user_id"]
    configured = list_configured_providers(user_id)

    hints = {
        "anthropic": "https://console.anthropic.com/settings/keys",
        "google":    "https://aistudio.google.com/app/apikey",
        "openai":    "https://platform.openai.com/api-keys",
        "ollama":    "No requiere API key (modelo local)",
    }

    return {
        "keys": [
            ApiKeyStatus(
                provider=p,
                configured=p in configured,
                hint=hints.get(p, ""),
            )
            for p in SUPPORTED_PROVIDERS
        ]
    }


@router.put("/keys", summary="Guardar o actualizar una API key")
def upsert_key(
    body: ApiKeyRequest,
    current_user: dict = Depends(get_current_user),
):
    """
    Guarda o reemplaza la API key de un proveedor.
    La key se **cifra** antes de almacenarse en Supabase.
    """
    provider = body.provider.lower()

    if provider == "ollama":
        raise HTTPException(status_code=422, detail="Ollama no requiere API key.")

    if provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(
            status_code=422,
            detail=f"Proveedor no válido. Usa: {', '.join(p for p in SUPPORTED_PROVIDERS if p != 'ollama')}",
        )

    save_api_key(current_user["user_id"], provider, body.api_key)

    return {
        "message": f"API key de {provider.capitalize()} guardada correctamente.",
        "provider": provider,
    }


@router.delete("/keys/{provider}", summary="Eliminar una API key")
def remove_key(
    provider: str,
    current_user: dict = Depends(get_current_user),
):
    """Elimina la API key de un proveedor específico."""
    provider = provider.lower()
    if provider == "ollama":
        raise HTTPException(status_code=422, detail="Ollama no tiene API key que eliminar.")

    deleted = delete_api_key(current_user["user_id"], provider)
    if not deleted:
        raise HTTPException(
            status_code=404,
            detail=f"No tienes API key configurada para {provider}.",
        )
    return {"message": f"API key de {provider.capitalize()} eliminada."}
