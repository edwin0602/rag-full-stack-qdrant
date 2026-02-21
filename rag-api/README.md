# RAG API - Local con Ollama + ChromaDB

Sistema RAG (Retrieval-Augmented Generation) 100% local. Sube documentos y haz preguntas sobre ellos a través de una API REST.

## Stack

| Componente | Tecnología |
|------------|------------|
| API | FastAPI |
| Embeddings | Ollama (`nomic-embed-text`) |
| LLM | Ollama (`llama3`) |
| Vector DB | ChromaDB (persistente local) |
| Archivos | .txt, .md, .pdf, .py, .html, .csv, .json |

---

## Instalación con Docker Compose (recomendado)

Solo necesitas tener **Docker** instalado. Los modelos se descargan automáticamente.

```bash
# Levantar todo (Ollama + descarga de modelos + API)
docker compose up -d
```

La primera vez tardará unos minutos mientras descarga los modelos (~5 GB en total).
Una vez listo, la API estará en: **http://localhost:8000/docs**

> **¿Tienes GPU NVIDIA?** Usa el compose alternativo para acelerar la inferencia:
> ```bash
> docker compose -f docker-compose.gpu.yml up -d
> ```

### Comandos útiles

```bash
# Ver logs en tiempo real
docker compose logs -f

# Ver solo los logs de la API
docker compose logs -f api

# Ver si los modelos terminaron de descargarse
docker compose logs ollama-init

# Detener todo
docker compose down

# Detener y borrar datos (ChromaDB + uploads)
docker compose down -v
```

---

## Instalación manual (sin Docker)

### 1. Instalar Ollama

```bash
# macOS / Linux
curl -fsSL https://ollama.ai/install.sh | sh

# Windows: descarga desde https://ollama.ai
```

### 2. Descargar los modelos necesarios

```bash
ollama pull nomic-embed-text   # modelo de embeddings (~274 MB)
ollama pull llama3              # modelo LLM (~4.7 GB)
```

### 3. Configurar el proyecto

```bash
pip install -r requirements.txt
cp .env.example .env
```

### 4. Iniciar la API

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

La documentación interactiva estará en: **http://localhost:8000/docs**

---

## Uso de la API

### Subir un documento

```bash
curl -X POST "http://localhost:8000/documents/upload" \
  -F "file=@mi_documento.pdf"
```

Respuesta:
```json
{
  "doc_id": "a1b2c3d4-...",
  "filename": "mi_documento.pdf",
  "chunks_stored": 42,
  "message": "Documento indexado exitosamente en 42 chunks."
}
```

### Hacer una pregunta

```bash
curl -X POST "http://localhost:8000/query/" \
  -H "Content-Type: application/json" \
  -d '{"question": "¿De qué trata el documento?"}'
```

Respuesta:
```json
{
  "question": "¿De qué trata el documento?",
  "answer": "El documento trata sobre...",
  "sources": [
    {
      "text": "fragmento relevante...",
      "filename": "mi_documento.pdf",
      "chunk_index": 5,
      "score": 0.923
    }
  ],
  "model_used": "llama3"
}
```

### Preguntar sobre un documento específico

```bash
curl -X POST "http://localhost:8000/query/" \
  -H "Content-Type: application/json" \
  -d '{"question": "¿Cuál es la conclusión?", "doc_id": "a1b2c3d4-..."}'
```

### Listar documentos indexados

```bash
curl http://localhost:8000/documents/
```

### Eliminar un documento

```bash
curl -X DELETE "http://localhost:8000/documents/{doc_id}"
```

### Solo buscar chunks (sin LLM)

```bash
curl -X POST "http://localhost:8000/query/search" \
  -H "Content-Type: application/json" \
  -d '{"question": "contrato de arrendamiento", "top_k": 5}'
```

---

## Estructura del proyecto

```
rag-api/
├── app/
│   ├── main.py               # FastAPI app y middlewares
│   ├── config.py             # Configuración (modelos, chunk size, etc.)
│   ├── services.py           # Lógica: embeddings, ChromaDB, Ollama
│   └── routers/
│       ├── documents.py      # Endpoints: subir, listar, eliminar
│       └── query.py          # Endpoints: RAG y búsqueda
├── Dockerfile
├── docker-compose.yml        # CPU (cualquier máquina)
├── docker-compose.gpu.yml    # GPU NVIDIA (inferencia acelerada)
├── .dockerignore
├── .env.example
├── requirements.txt
└── README.md
```

---

## Configuración avanzada

Edita `.env` para ajustar el comportamiento:

```env
# Cambiar el modelo LLM (debe estar descargado en Ollama)
LLM_MODEL=llama3.2        # más rápido
LLM_MODEL=mistral         # buena alternativa
LLM_MODEL=deepseek-r1     # razonamiento

# Ajustar chunks para documentos largos
CHUNK_SIZE=1000
CHUNK_OVERLAP=100

# Recuperar más contexto
TOP_K_RESULTS=6
```

---

## Solución de problemas

**Error: "Ollama no está disponible"**
```bash
ollama serve   # inicia el servidor Ollama
```

**Error al procesar PDF**
```bash
pip install pypdf
```

**Respuestas poco precisas**
- Reduce `CHUNK_SIZE` a 300-400 para documentos muy técnicos
- Aumenta `TOP_K_RESULTS` a 6-8
- Prueba con `llama3.2` o `mistral`
