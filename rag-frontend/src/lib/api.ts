const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

function getToken(): string | null {
  if (typeof window === 'undefined') return null
  return localStorage.getItem('access_token')
}

function authHeaders(): HeadersInit {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...authHeaders(), ...(init.headers || {}) },
  })
  const data = await res.json()
  if (!res.ok) throw new Error(data.detail || 'Error en la solicitud')
  return data as T
}

// ── Auth ──────────────────────────────────────────────────────────────────────
export const api = {
  auth: {
    register: (email: string, password: string) =>
      request<{ access_token: string; user_id: string; email: string }>('/auth/register', {
        method: 'POST', body: JSON.stringify({ email, password }),
      }),
    login: (email: string, password: string) =>
      request<{ access_token: string; user_id: string; email: string }>('/auth/login', {
        method: 'POST', body: JSON.stringify({ email, password }),
      }),
    logout: () => request('/auth/logout', { method: 'POST' }),
    me: () => request<{ user_id: string; email: string }>('/auth/me'),
  },

  // ── Models ────────────────────────────────────────────────────────────────
  models: {
    providers: () => request<{ providers: Provider[] }>('/models/providers'),
    getPreference: () => request<{ provider: string; model: string; is_configured: boolean }>('/models/preference'),
    setPreference: (provider: string, model: string) =>
      request('/models/preference', { method: 'PUT', body: JSON.stringify({ provider, model }) }),
    getKeys: () => request<{ keys: KeyStatus[] }>('/models/keys'),
    saveKey: (provider: string, api_key: string) =>
      request('/models/keys', { method: 'PUT', body: JSON.stringify({ provider, api_key }) }),
    deleteKey: (provider: string) =>
      request(`/models/keys/${provider}`, { method: 'DELETE' }),
  },

  // ── Documents ─────────────────────────────────────────────────────────────
  documents: {
    upload: (file: File, chunkSize?: number) => {
      const form = new FormData()
      form.append('file', file)
      return fetch(`${BASE}/documents/upload${chunkSize ? `?chunk_size=${chunkSize}` : ''}`, {
        method: 'POST',
        headers: authHeaders(),
        body: form,
      }).then(async r => { const d = await r.json(); if (!r.ok) throw new Error(d.detail); return d })
    },
    me: () => request<{ doc_id: string; filename: string; user_id: string }>('/documents/me'),
    delete: () => request('/documents/me', { method: 'DELETE' }),
  },

  // ── Query ─────────────────────────────────────────────────────────────────
  query: {
    ask: (question: string, top_k = 4) =>
      request<QueryResponse>('/query/', {
        method: 'POST', body: JSON.stringify({ question, top_k }),
      }),
  },
}

// ── Types ─────────────────────────────────────────────────────────────────────
export interface Provider {
  id: string
  models: { id: string; name: string; description: string }[]
  default_model: string
  requires_api_key: boolean
}

export interface KeyStatus {
  provider: string
  configured: boolean
  hint: string
}

export interface QueryResponse {
  question: string
  answer: string
  sources: { text: string; filename: string; chunk_index: number; score: number }[]
  provider: string
  model_used: string
  document_filename: string
}

// Patch: add usage to QueryResponse (overrides previous interface)
export interface QueryResponseWithUsage extends QueryResponse {
  usage: { input_tokens: number; output_tokens: number; total_tokens: number; cost_usd: number }
}
