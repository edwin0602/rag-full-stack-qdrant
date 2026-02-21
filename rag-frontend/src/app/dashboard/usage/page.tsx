'use client'
import { useState, useEffect } from 'react'
import { api } from '@/lib/api'
import { BarChart3, Zap, DollarSign, MessageSquare, RefreshCw } from 'lucide-react'

interface UsageSummary {
  total_input_tokens: number
  total_output_tokens: number
  total_tokens: number
  total_cost_usd: number
  total_queries: number
}

interface ModelUsage {
  provider: string
  model: string
  input_tokens: number
  output_tokens: number
  total_tokens: number
  total_cost_usd: number
  query_count: number
  updated_at: string
}

interface UsageData {
  summary: UsageSummary
  by_model: ModelUsage[]
}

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
  ollama:    'Ollama',
}

function fmt(n: number) {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`
  if (n >= 1_000)     return `${(n / 1_000).toFixed(1)}K`
  return n.toString()
}

function fmtCost(n: number) {
  if (n === 0) return '$0.00'
  if (n < 0.000001) return '<$0.000001'
  if (n < 0.01) return `$${n.toFixed(6)}`
  return `$${n.toFixed(4)}`
}

function fmtDate(iso: string) {
  return new Date(iso).toLocaleDateString('es', { day: '2-digit', month: 'short', year: 'numeric' })
}

function StatCard({ icon: Icon, label, value, sub }: {
  icon: any; label: string; value: string; sub?: string
}) {
  return (
    <div className="p-5 bg-paper border border-mist rounded-sm">
      <div className="flex items-center gap-2 mb-3">
        <Icon size={14} className="text-slate" />
        <span className="font-mono text-xs text-slate uppercase tracking-wider">{label}</span>
      </div>
      <p className="font-display text-3xl text-ink">{value}</p>
      {sub && <p className="font-mono text-xs text-slate mt-1">{sub}</p>}
    </div>
  )
}

export default function UsagePage() {
  const [data, setData] = useState<UsageData | null>(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)

  const load = async (showRefresh = false) => {
    if (showRefresh) setRefreshing(true)
    try {
      const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'}/usage/me`, {
        headers: { Authorization: `Bearer ${localStorage.getItem('access_token')}` },
      })
      setData(await res.json())
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }

  useEffect(() => { load() }, [])

  if (loading) return (
    <div className="flex items-center justify-center h-64">
      <div className="w-6 h-6 border-2 border-ink border-t-transparent rounded-full animate-spin" />
    </div>
  )

  const s = data?.summary
  const rows = data?.by_model || []
  const maxTokens = Math.max(...rows.map(r => r.total_tokens), 1)

  return (
    <div className="max-w-3xl animate-fade-up space-y-10">
      <div className="flex items-end justify-between">
        <div>
          <p className="font-mono text-xs text-slate uppercase tracking-widest mb-2">Estadísticas</p>
          <h1 className="font-display text-4xl text-ink">Consumo de Tokens</h1>
        </div>
        <button onClick={() => load(true)} disabled={refreshing}
          className="flex items-center gap-2 px-4 py-2 border border-mist hover:border-ink font-mono text-xs text-slate hover:text-ink transition-all rounded-sm">
          <RefreshCw size={12} className={refreshing ? 'animate-spin' : ''} />
          Actualizar
        </button>
      </div>

      {/* Summary cards */}
      {s && (
        <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
          <StatCard icon={MessageSquare} label="Consultas"     value={s.total_queries.toString()} />
          <StatCard icon={Zap}           label="Tokens totales" value={fmt(s.total_tokens)}
            sub={`${fmt(s.total_input_tokens)} in · ${fmt(s.total_output_tokens)} out`} />
          <StatCard icon={BarChart3}     label="Tokens entrada" value={fmt(s.total_input_tokens)} />
          <StatCard icon={DollarSign}    label="Costo estimado" value={fmtCost(s.total_cost_usd)}
            sub="Ollama = $0 (local)" />
        </div>
      )}

      {/* By model */}
      {rows.length === 0 ? (
        <div className="py-16 text-center">
          <p className="font-display text-xl text-ink mb-2">Sin datos aún</p>
          <p className="font-mono text-xs text-slate">Haz tu primera consulta en el Chat para ver el consumo.</p>
        </div>
      ) : (
        <section>
          <h2 className="font-mono text-xs text-slate uppercase tracking-widest mb-5">Por modelo</h2>
          <div className="space-y-3">
            {rows.map((r, i) => (
              <div key={i} className="p-5 bg-paper border border-mist rounded-sm">
                {/* Header */}
                <div className="flex items-center justify-between mb-4">
                  <div className="flex items-center gap-3">
                    <div className="w-2.5 h-2.5 rounded-full flex-shrink-0"
                      style={{ background: PROVIDER_COLORS[r.provider] || '#8A8578' }} />
                    <div>
                      <span className="font-mono text-sm font-medium text-ink">{r.model}</span>
                      <span className="ml-2 font-mono text-xs text-slate">
                        {PROVIDER_LABELS[r.provider] || r.provider}
                      </span>
                    </div>
                  </div>
                  <div className="text-right">
                    <p className="font-mono text-sm font-medium text-ink">{fmtCost(r.total_cost_usd)}</p>
                    <p className="font-mono text-xs text-slate">{r.query_count} consulta{r.query_count !== 1 ? 's' : ''}</p>
                  </div>
                </div>

                {/* Token bar */}
                <div className="mb-3">
                  <div className="flex justify-between font-mono text-xs text-slate mb-1.5">
                    <span>{fmt(r.total_tokens)} tokens totales</span>
                    <span>{Math.round((r.total_tokens / maxTokens) * 100)}%</span>
                  </div>
                  <div className="h-1.5 bg-mist rounded-full overflow-hidden">
                    <div className="h-full rounded-full transition-all duration-700"
                      style={{
                        width: `${(r.total_tokens / maxTokens) * 100}%`,
                        background: PROVIDER_COLORS[r.provider] || '#8A8578',
                      }} />
                  </div>
                </div>

                {/* Token breakdown */}
                <div className="flex gap-6">
                  <div>
                    <p className="font-mono text-xs text-slate">Entrada</p>
                    <p className="font-mono text-sm text-ink">{fmt(r.input_tokens)}</p>
                  </div>
                  <div>
                    <p className="font-mono text-xs text-slate">Salida</p>
                    <p className="font-mono text-sm text-ink">{fmt(r.output_tokens)}</p>
                  </div>
                  <div className="ml-auto text-right">
                    <p className="font-mono text-xs text-slate">Última consulta</p>
                    <p className="font-mono text-xs text-ink">{fmtDate(r.updated_at)}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <p className="mt-4 font-mono text-xs text-slate">
            * Costos estimados basados en precios oficiales de cada proveedor. Ollama no tiene costo (local).
          </p>
        </section>
      )}
    </div>
  )
}
