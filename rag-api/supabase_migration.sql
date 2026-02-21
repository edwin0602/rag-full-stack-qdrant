-- =============================================================================
-- RAG API - Migración Supabase
-- Ejecuta este SQL en: Supabase Dashboard → SQL Editor → New query
-- =============================================================================

-- Tabla para registrar el documento activo de cada usuario
CREATE TABLE IF NOT EXISTS user_documents (
    id          UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    doc_id      TEXT        NOT NULL,          -- ID del documento en ChromaDB
    filename    TEXT        NOT NULL,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    -- Un usuario solo puede tener UN documento activo
    CONSTRAINT uq_user_document UNIQUE (user_id)
);

-- Índice para búsquedas por user_id
CREATE INDEX IF NOT EXISTS idx_user_documents_user_id ON user_documents(user_id);

-- Trigger para actualizar updated_at automáticamente
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE OR REPLACE TRIGGER trg_user_documents_updated_at
    BEFORE UPDATE ON user_documents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- =============================================================================
-- Row Level Security (RLS)
-- El backend usa service_role key que bypasea RLS.
-- Habilitamos RLS de todas formas por buena práctica (protege accesos directos).
-- =============================================================================

ALTER TABLE user_documents ENABLE ROW LEVEL SECURITY;

-- Los usuarios solo pueden ver su propio documento (acceso directo vía anon key)
CREATE POLICY "users_select_own" ON user_documents
    FOR SELECT USING (auth.uid() = user_id);

-- El backend (service_role) puede hacer todo sin restricciones
-- No se necesita policy para service_role ya que bypasea RLS automáticamente.

-- =============================================================================
-- Verificación: ejecuta esto para confirmar que la tabla quedó bien
-- =============================================================================
-- SELECT * FROM user_documents LIMIT 5;

-- =============================================================================
-- Migración v3: Modelos y API Keys por usuario
-- =============================================================================

-- Preferencias de modelo del usuario
CREATE TABLE IF NOT EXISTS user_model_preferences (
    id         UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id    UUID        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    provider   TEXT        NOT NULL CHECK (provider IN ('anthropic','google','openai','ollama')),
    model      TEXT        NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_user_model_pref UNIQUE (user_id)
);

CREATE INDEX IF NOT EXISTS idx_model_prefs_user ON user_model_preferences(user_id);

-- API keys cifradas por proveedor y usuario
CREATE TABLE IF NOT EXISTS user_api_keys (
    id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    provider      TEXT        NOT NULL CHECK (provider IN ('anthropic','google','openai')),
    encrypted_key TEXT        NOT NULL,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_user_provider_key UNIQUE (user_id, provider)
);

CREATE INDEX IF NOT EXISTS idx_api_keys_user ON user_api_keys(user_id);

-- RLS
ALTER TABLE user_model_preferences ENABLE ROW LEVEL SECURITY;
ALTER TABLE user_api_keys          ENABLE ROW LEVEL SECURITY;

CREATE POLICY "users_own_prefs" ON user_model_preferences
    FOR SELECT USING (auth.uid() = user_id);

-- Las API keys NUNCA son visibles directamente (service_role las maneja)
CREATE POLICY "no_direct_key_access" ON user_api_keys
    FOR SELECT USING (false);

-- Trigger updated_at para preferencias
CREATE OR REPLACE TRIGGER trg_model_prefs_updated_at
    BEFORE UPDATE ON user_model_preferences
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

CREATE OR REPLACE TRIGGER trg_api_keys_updated_at
    BEFORE UPDATE ON user_api_keys
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();

-- =============================================================================
-- Migración v4: Tracking de tokens por usuario
-- =============================================================================

CREATE TABLE IF NOT EXISTS user_token_usage (
    id            UUID        PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID        NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    provider      TEXT        NOT NULL,
    model         TEXT        NOT NULL,
    input_tokens  BIGINT      NOT NULL DEFAULT 0,
    output_tokens BIGINT      NOT NULL DEFAULT 0,
    total_cost_usd NUMERIC(12,6) NOT NULL DEFAULT 0,
    query_count   BIGINT      NOT NULL DEFAULT 1,
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    CONSTRAINT uq_user_provider_model UNIQUE (user_id, provider, model)
);

CREATE INDEX IF NOT EXISTS idx_token_usage_user ON user_token_usage(user_id);

ALTER TABLE user_token_usage ENABLE ROW LEVEL SECURITY;

CREATE POLICY "users_own_usage" ON user_token_usage
    FOR SELECT USING (auth.uid() = user_id);

CREATE OR REPLACE TRIGGER trg_token_usage_updated_at
    BEFORE UPDATE ON user_token_usage
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
