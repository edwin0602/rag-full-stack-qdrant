import sys, traceback
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

try:
    from app.routers import documents, query, auth, models, usage
except Exception as e:
    print("❌ ERROR al importar routers:", e, file=sys.stderr)
    traceback.print_exc(file=sys.stderr)
    raise

app = FastAPI(
    title="RAG API - Multi-Proveedor",
    description="Sistema RAG con Ollama + ChromaDB + Supabase Auth + tracking de tokens.",
    version="4.0.0",
)

app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

app.include_router(auth.router,      prefix="/auth",      tags=["Autenticación"])
app.include_router(models.router,    prefix="/models",    tags=["Modelos & API Keys"])
app.include_router(documents.router, prefix="/documents", tags=["Documentos"])
app.include_router(query.router,     prefix="/query",     tags=["Consultas RAG"])
app.include_router(usage.router,     prefix="/usage",     tags=["Consumo de Tokens"])

@app.get("/", tags=["Health"])
def root():
    return {"status": "ok", "version": "4.0.0"}

@app.get("/health", tags=["Health"])
def health():
    return {"status": "healthy"}

@app.get("/routes-debug", include_in_schema=False)
def list_routes():
    return [{"path": r.path, "methods": list(r.methods)} for r in app.routes if hasattr(r, "methods")]
