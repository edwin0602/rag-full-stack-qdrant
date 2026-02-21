'use client'
import { useState, useEffect } from 'react'
import { api, Provider, KeyStatus } from '@/lib/api'
import { Check, Key, Trash2, ChevronDown, ExternalLink, RefreshCw, Cpu } from 'lucide-react'

const PROVIDER_COLORS: Record<string, string> = {
  anthropic: '#C8401A',
  google:    '#4285F4',
  openai:    '#10A37F',
  ollama:    '#6B5CF5',
}

const PROVIDER_LABELS: Record<string, string> = {
  anthropic: 'Anthropic',
  google:    'Google',
  openai:    'OpenAI',
  ollama:    'Ollama (local)',
}

export default function ModelsPage() {
  const [providers, setProviders] = useState<Provider[]>([])
  const [keys, setKeys] = useState<KeyStatus[]>([])
  const [pref, setPref] = useState<{ provider: string; model: string } | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [selectedProvider, setSelectedProvider] = useState('')
  const [selectedModel, setSelectedModel] = useState('')
  const [apiKeyInputs, setApiKeyInputs] = useState<Record<string, string>>({})
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const notify = (type: 'success' | 'error', text: string) => {
    setMessage({ type, text }); setTimeout(() => setMessage(null), 4000)
  }

  useEffect(() => {
    Promise.all([api.models.providers(), api.models.getPreference(), api.models.getKeys()])
      .then(([p, pref, k]) => {
        setProviders(p.providers)
        setPref(pref); setSelectedProvider(pref.provider); setSelectedModel(pref.model)
        setKeys(k.keys)
      })
      .finally(() => setLoading(false))
  }, [])

  const savePreference = async () => {
    setSaving(true)
    try {
      await api.models.setPreference(selectedProvider, selectedModel)
      setPref({ provider: selectedProvider, model: selectedModel })
      notify('success', 'Modelo guardado correctamente.')
    } catch (err: any) { notify('error', err.message) }
    finally { setSaving(false) }
  }

  const saveKey = async (provider: string) => {
    const key = apiKeyInputs[provider]?.trim()
    if (!key) return
    try {
      await api.models.saveKey(provider, key)
      setApiKeyInputs(prev => ({ ...prev, [provider]: '' }))
      const k = await api.models.getKeys(); setKeys(k.keys)
      notify('success', `API key de ${PROVIDER_LABELS[provider]} guardada.`)
    } catch (err: any) { notify('error', err.message) }
  }

  const deleteKey = async (provider: string) => {
    if (!confirm(`¿Eliminar la API key de ${PROVIDER_LABELS[provider]}?`)) return
    try {
      await api.models.deleteKey(provider)
      const k = await api.models.getKeys(); setKeys(k.keys)
      notify('success', 'API key eliminada.')
    } catch (err: any) { notify('error', err.message) }
  }

  const currentProvider = providers.find(p => p.id === selectedProvider)
  const keyStatus = (p: string) => keys.find(k => k.provider === p)

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-6 h-6 border-2 border-ink border-t-transparent rounded-full animate-spin" />
    </div>
  )

  return (
    <div className="max-w-2xl animate-fade-up space-y-10">
      <div>
        <p className="font-mono text-xs text-slate uppercase tracking-widest mb-2">Configuración</p>
        <h1 className="font-display text-4xl text-ink">Modelos & API Keys</h1>
      </div>

      {message && (
        <div className={`px-4 py-3 rounded-sm border text-sm font-mono animate-fade-in flex items-center gap-3
          ${message.type === 'success' ? 'bg-green-50 border-green-200 text-green-800' : 'bg-red-50 border-red-200 text-red-700'}`}>
          {message.type === 'success' ? <Check size={14}/> : null}
          {message.text}
        </div>
      )}

      {/* Model selector */}
      <section>
        <h2 className="font-mono text-xs text-slate uppercase tracking-widest mb-5 flex items-center gap-2">
          <Cpu size={12} /> Modelo preferido
        </h2>

        {pref && (
          <div className="mb-4 px-4 py-2 bg-ink rounded-sm inline-flex items-center gap-2">
            <div className="w-2 h-2 rounded-full bg-accent" />
            <span className="font-mono text-xs text-paper">
              Actual: {PROVIDER_LABELS[pref.provider]} — {pref.model}
            </span>
          </div>
        )}

        {/* Provider tabs */}
        <div className="flex gap-2 mb-4 flex-wrap">
          {providers.map(p => (
            <button key={p.id} onClick={() => { setSelectedProvider(p.id); setSelectedModel(p.default_model) }}
              className={`px-4 py-2 rounded-sm font-mono text-xs transition-all border
                ${selectedProvider === p.id ? 'text-paper border-transparent' : 'border-mist text-slate hover:text-ink hover:border-ink bg-paper'}`}
              style={selectedProvider === p.id ? { background: PROVIDER_COLORS[p.id] } : {}}>
              {PROVIDER_LABELS[p.id]}
            </button>
          ))}
        </div>

        {/* Model dropdown */}
        {currentProvider && (
          <div className="relative mb-4">
            <select value={selectedModel} onChange={e => setSelectedModel(e.target.value)}
              className="w-full px-4 py-3 bg-mist border border-mist focus:border-ink outline-none font-mono text-sm text-ink rounded-sm appearance-none cursor-pointer">
              {currentProvider.models.map(m => (
                <option key={m.id} value={m.id}>{m.name} — {m.description}</option>
              ))}
            </select>
            <ChevronDown size={14} className="absolute right-4 top-1/2 -translate-y-1/2 text-slate pointer-events-none" />
          </div>
        )}

        <button onClick={savePreference} disabled={saving}
          className="px-6 py-2.5 bg-ink text-paper font-mono text-xs uppercase tracking-wider hover:bg-accent transition-colors rounded-sm flex items-center gap-2 disabled:opacity-50">
          {saving ? <RefreshCw size={12} className="animate-spin" /> : <Check size={12} />}
          Guardar preferencia
        </button>
      </section>

      {/* API Keys */}
      <section>
        <h2 className="font-mono text-xs text-slate uppercase tracking-widest mb-5 flex items-center gap-2">
          <Key size={12} /> API Keys
        </h2>
        <div className="space-y-4">
          {providers.filter(p => p.requires_api_key).map(p => {
            const ks = keyStatus(p.id)
            return (
              <div key={p.id} className="p-5 bg-paper border border-mist rounded-sm">
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-2 h-2 rounded-full" style={{ background: PROVIDER_COLORS[p.id] }} />
                    <span className="font-mono text-sm font-medium text-ink">{PROVIDER_LABELS[p.id]}</span>
                    {ks?.configured && (
                      <span className="px-2 py-0.5 bg-green-100 text-green-700 font-mono text-xs rounded-sm flex items-center gap-1">
                        <Check size={10} /> Configurada
                      </span>
                    )}
                  </div>
                  <div className="flex items-center gap-2">
                    {ks?.hint && (
                      <a href={ks.hint} target="_blank" rel="noreferrer"
                        className="text-slate hover:text-ink transition-colors">
                        <ExternalLink size={13} />
                      </a>
                    )}
                    {ks?.configured && (
                      <button onClick={() => deleteKey(p.id)} className="text-slate hover:text-red-500 transition-colors">
                        <Trash2 size={13} />
                      </button>
                    )}
                  </div>
                </div>
                <div className="flex gap-2">
                  <input
                    type="password"
                    value={apiKeyInputs[p.id] || ''}
                    onChange={e => setApiKeyInputs(prev => ({ ...prev, [p.id]: e.target.value }))}
                    placeholder={ks?.configured ? '••••••••••••••••••••• (actualizar)' : 'Pega tu API key aquí'}
                    className="flex-1 px-3 py-2 bg-mist border border-mist focus:border-ink outline-none font-mono text-xs text-ink rounded-sm"
                  />
                  <button onClick={() => saveKey(p.id)} disabled={!apiKeyInputs[p.id]?.trim()}
                    className="px-4 py-2 bg-ink text-paper font-mono text-xs hover:bg-accent transition-colors rounded-sm disabled:opacity-40">
                    Guardar
                  </button>
                </div>
              </div>
            )
          })}

          {/* Ollama info */}
          <div className="p-5 bg-paper border border-mist rounded-sm opacity-60">
            <div className="flex items-center gap-3">
              <div className="w-2 h-2 rounded-full" style={{ background: PROVIDER_COLORS.ollama }} />
              <span className="font-mono text-sm text-ink">Ollama (local)</span>
              <span className="px-2 py-0.5 bg-purple-100 text-purple-700 font-mono text-xs rounded-sm">Sin key</span>
            </div>
            <p className="font-mono text-xs text-slate mt-2">Siempre disponible. No requiere API key.</p>
          </div>
        </div>
      </section>
    </div>
  )
}
