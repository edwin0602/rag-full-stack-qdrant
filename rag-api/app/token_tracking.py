"""
Servicio de tracking de tokens por usuario.

Tabla `user_token_usage`:
  - user_id        UUID
  - provider       TEXT
  - model          TEXT
  - input_tokens   BIGINT  (acumulado)
  - output_tokens  BIGINT  (acumulado)
  - total_cost_usd NUMERIC (acumulado)
  - query_count    BIGINT  (número de consultas)
  - updated_at     TIMESTAMPTZ

Un row por (user_id, provider, model). Se hace upsert sumando los valores.
"""
from __future__ import annotations
from typing import Optional
from app.supabase_client import get_supabase

TABLE = "user_token_usage"


def record_usage(
    user_id: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cost_usd: float,
) -> None:
    """Acumula el uso de tokens para un usuario/proveedor/modelo."""
    supabase = get_supabase()

    # Obtener row actual si existe
    res = (
        supabase.table(TABLE)
        .select("input_tokens, output_tokens, total_cost_usd, query_count")
        .eq("user_id", user_id)
        .eq("provider", provider)
        .eq("model", model)
        .limit(1)
        .execute()
    )

    if res.data:
        current = res.data[0]
        supabase.table(TABLE).update({
            "input_tokens":   current["input_tokens"]   + input_tokens,
            "output_tokens":  current["output_tokens"]  + output_tokens,
            "total_cost_usd": float(current["total_cost_usd"]) + cost_usd,
            "query_count":    current["query_count"]    + 1,
            "updated_at":     "now()",
        }).eq("user_id", user_id).eq("provider", provider).eq("model", model).execute()
    else:
        supabase.table(TABLE).insert({
            "user_id":        user_id,
            "provider":       provider,
            "model":          model,
            "input_tokens":   input_tokens,
            "output_tokens":  output_tokens,
            "total_cost_usd": cost_usd,
            "query_count":    1,
        }).execute()


def get_usage_by_user(user_id: str) -> dict:
    """Retorna el resumen de uso de tokens del usuario agrupado por proveedor/modelo."""
    supabase = get_supabase()
    res = (
        supabase.table(TABLE)
        .select("provider, model, input_tokens, output_tokens, total_cost_usd, query_count, updated_at")
        .eq("user_id", user_id)
        .order("total_cost_usd", desc=True)
        .execute()
    )

    rows = res.data or []

    total_input  = sum(r["input_tokens"]          for r in rows)
    total_output = sum(r["output_tokens"]          for r in rows)
    total_cost   = sum(float(r["total_cost_usd"])  for r in rows)
    total_queries= sum(r["query_count"]            for r in rows)

    return {
        "summary": {
            "total_input_tokens":  total_input,
            "total_output_tokens": total_output,
            "total_tokens":        total_input + total_output,
            "total_cost_usd":      round(total_cost, 6),
            "total_queries":       total_queries,
        },
        "by_model": [
            {
                "provider":       r["provider"],
                "model":          r["model"],
                "input_tokens":   r["input_tokens"],
                "output_tokens":  r["output_tokens"],
                "total_tokens":   r["input_tokens"] + r["output_tokens"],
                "total_cost_usd": round(float(r["total_cost_usd"]), 6),
                "query_count":    r["query_count"],
                "updated_at":     r["updated_at"],
            }
            for r in rows
        ],
    }
