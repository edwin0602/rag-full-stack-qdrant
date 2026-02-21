from fastapi import APIRouter, Depends
from app.supabase_client import get_current_user
from app.token_tracking import get_usage_by_user

router = APIRouter()


@router.get("/me", summary="Mi consumo de tokens")
def my_usage(current_user: dict = Depends(get_current_user)):
    """
    Devuelve el consumo acumulado de tokens del usuario autenticado,
    desglosado por proveedor/modelo y con el total general.

    - `total_cost_usd`: costo estimado basado en precios oficiales de cada proveedor.
    - Ollama siempre tiene costo 0 (modelo local).
    - Requiere `Authorization: Bearer <token>`.
    """
    return get_usage_by_user(current_user["user_id"])
