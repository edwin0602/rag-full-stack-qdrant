"""
Capa de abstracción de proveedores LLM.
Ahora devuelve TokenUsage junto con el texto generado.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal
from fastapi import HTTPException

Provider = Literal["anthropic", "google", "openai", "ollama"]

PROVIDER_MODELS: dict[str, list[dict]] = {
    "anthropic": [
        {"id": "claude-opus-4-5",         "name": "Claude Opus 4.5",    "description": "Más potente"},
        {"id": "claude-sonnet-4-5",        "name": "Claude Sonnet 4.5",  "description": "Equilibrado (recomendado)"},
        {"id": "claude-haiku-4-5-20251001","name": "Claude Haiku 4.5",   "description": "Más rápido y económico"},
    ],
    "google": [
        {"id": "gemini-2.0-flash",         "name": "Gemini 2.0 Flash",          "description": "Rápido y eficiente"},
        {"id": "gemini-2.0-flash-thinking", "name": "Gemini 2.0 Flash Thinking", "description": "Con razonamiento"},
        {"id": "gemini-1.5-pro",           "name": "Gemini 1.5 Pro",            "description": "Alta capacidad"},
    ],
    "openai": [
        {"id": "gpt-4o",      "name": "GPT-4o",      "description": "Más potente"},
        {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "description": "Rápido y económico"},
        {"id": "o3-mini",     "name": "o3-mini",      "description": "Razonamiento avanzado"},
    ],
    "ollama": [
        {"id": "llama3",      "name": "Llama 3",     "description": "Meta, uso general"},
        {"id": "llama3.2",    "name": "Llama 3.2 (3B)", "description": "Meta, uso general, rápido y capaz"},
        {"id": "mistral",     "name": "Mistral",     "description": "Eficiente y preciso"},
        {"id": "deepseek-r1", "name": "DeepSeek R1", "description": "Razonamiento"},
        {"id": "phi3",        "name": "Phi-3",       "description": "Microsoft, liviano"},
    ],
}

DEFAULT_MODELS: dict[str, str] = {
    "anthropic": "claude-sonnet-4-5",
    "google":    "gemini-2.0-flash",
    "openai":    "gpt-4o-mini",
    "ollama":    "llama3",
}

# Precios por 1M tokens (USD) — input / output
# Fuente: páginas oficiales de cada proveedor (Feb 2025)
PRICING: dict[str, dict[str, dict[str, float]]] = {
    "anthropic": {
        "claude-opus-4-5":          {"input": 15.0,  "output": 75.0},
        "claude-sonnet-4-5":        {"input": 3.0,   "output": 15.0},
        "claude-haiku-4-5-20251001":{"input": 0.8,   "output": 4.0},
    },
    "google": {
        "gemini-2.0-flash":         {"input": 0.075, "output": 0.30},
        "gemini-2.0-flash-thinking":{"input": 0.075, "output": 0.30},
        "gemini-1.5-pro":           {"input": 1.25,  "output": 5.0},
    },
    "openai": {
        "gpt-4o":      {"input": 2.5,  "output": 10.0},
        "gpt-4o-mini": {"input": 0.15, "output": 0.60},
        "o3-mini":     {"input": 1.10, "output": 4.40},
    },
    "ollama": {},  # local, sin costo
}


@dataclass
class LLMResult:
    text: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


def _calc_cost(provider: str, model: str, input_tokens: int, output_tokens: int) -> float:
    prices = PRICING.get(provider, {}).get(model)
    if not prices:
        return 0.0
    return (input_tokens * prices["input"] + output_tokens * prices["output"]) / 1_000_000


def _require_api_key(provider: str, api_key: str | None) -> str:
    if not api_key or not api_key.strip():
        raise HTTPException(
            status_code=422,
            detail=f"Necesitas configurar tu API Key de {provider.capitalize()} en /models/keys",
        )
    return api_key.strip()


# ── Proveedores ───────────────────────────────────────────────────────────────

def _generate_anthropic(prompt: str, api_key: str, model: str) -> LLMResult:
    import anthropic
    client = anthropic.Anthropic(api_key=api_key)
    msg = client.messages.create(
        model=model, max_tokens=2048,
        messages=[{"role": "user", "content": prompt}],
    )
    inp = msg.usage.input_tokens
    out = msg.usage.output_tokens
    return LLMResult(
        text=msg.content[0].text,
        input_tokens=inp, output_tokens=out,
        cost_usd=_calc_cost("anthropic", model, inp, out),
    )


def _generate_google(prompt: str, api_key: str, model: str) -> LLMResult:
    import google.generativeai as genai
    genai.configure(api_key=api_key)
    gen_model = genai.GenerativeModel(model)
    response = gen_model.generate_content(prompt)
    inp = response.usage_metadata.prompt_token_count or 0
    out = response.usage_metadata.candidates_token_count or 0
    return LLMResult(
        text=response.text,
        input_tokens=inp, output_tokens=out,
        cost_usd=_calc_cost("google", model, inp, out),
    )


def _generate_openai(prompt: str, api_key: str, model: str) -> LLMResult:
    from openai import OpenAI
    client = OpenAI(api_key=api_key)
    response = client.chat.completions.create(
        model=model, max_tokens=2048, temperature=0.2,
        messages=[{"role": "user", "content": prompt}],
    )
    inp = response.usage.prompt_tokens
    out = response.usage.completion_tokens
    return LLMResult(
        text=response.choices[0].message.content,
        input_tokens=inp, output_tokens=out,
        cost_usd=_calc_cost("openai", model, inp, out),
    )


def _generate_ollama(prompt: str, api_key: str | None, model: str) -> LLMResult:
    import requests
    from app.config import settings
    response = requests.post(
        f"{settings.OLLAMA_BASE_URL}/api/generate",
        json={"model": model, "prompt": prompt, "stream": False, "options": {"temperature": 0.2}},
        timeout=120,
    )
    response.raise_for_status()
    data = response.json()
    inp = data.get("prompt_eval_count", 0)
    out = data.get("eval_count", 0)
    return LLMResult(text=data["response"], input_tokens=inp, output_tokens=out, cost_usd=0.0)


# ── Dispatcher ────────────────────────────────────────────────────────────────

def generate_with_provider(
    prompt: str, provider: str, model: str, api_key: str | None = None,
) -> LLMResult:
    provider = provider.lower()
    try:
        if provider == "anthropic":
            return _generate_anthropic(prompt, _require_api_key("anthropic", api_key), model)
        elif provider == "google":
            return _generate_google(prompt, _require_api_key("google", api_key), model)
        elif provider == "openai":
            return _generate_openai(prompt, _require_api_key("openai", api_key), model)
        elif provider == "ollama":
            return _generate_ollama(prompt, api_key, model)
        else:
            raise HTTPException(status_code=422, detail=f"Proveedor '{provider}' no soportado.")
    except HTTPException:
        raise
    except Exception as e:
        msg = str(e).lower()
        if any(x in msg for x in ["invalid api key", "api_key", "unauthorized", "authentication"]):
            raise HTTPException(status_code=401, detail=f"API Key de {provider} inválida.")
        raise HTTPException(status_code=502, detail=f"Error al llamar a {provider}: {str(e)}")


def validate_model_for_provider(provider: str, model: str) -> None:
    known = [m["id"] for m in PROVIDER_MODELS.get(provider, [])]
    if known and model not in known:
        raise HTTPException(
            status_code=422,
            detail=f"Modelo '{model}' no reconocido para '{provider}'. Disponibles: {', '.join(known)}",
        )
