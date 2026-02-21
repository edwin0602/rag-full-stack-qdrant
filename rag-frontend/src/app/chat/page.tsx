'use client'
import { useState, useRef, useEffect } from 'react'
import { useRouter } from 'next/navigation'
import { api, QueryResponse } from '@/lib/api'
import { Send, FileText, ChevronDown, ChevronUp, Cpu } from 'lucide-react'

interface Message {
  id: string
  role: 'user' | 'assistant'
  content: string
  meta?: { provider: string; model: string; sources: QueryResponse['sources'] }
}

function SourceCard({ sources }: { sources: QueryResponse['sources'] }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="mt-3">
      <button onClick={() => setOpen(!open)}
        className="flex items-center gap-1.5 font-mono text-xs text-slate hover:text-ink transition-colors">
        {open ? <ChevronUp size={11} /> : <ChevronDown size={11} />}
        {sources.length} fuente{sources.length > 1 ? 's' : ''}
      </button>
      {open && (
        <div className="mt-2 space-y-2">
          {sources.map((s, i) => (
            <div key={i} className="px-3 py-2 bg-mist rounded-sm border-l-2 border-accent/40">
              <div className="flex items-center justify-between mb-1">
                <span className="font-mono text-xs text-slate">{s.filename} · chunk {s.chunk_index}</span>
                <span className="font-mono text-xs text-slate">{(s.score * 100).toFixed(0)}%</span>
              </div>
              <p className="font-mono text-xs text-ink leading-relaxed line-clamp-3">{s.text}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

function Dot() {
  return <span className="inline-block w-1.5 h-1.5 rounded-full bg-slate mx-0.5"
    style={{ animation: 'pulseDot 1.2s ease-in-out infinite' }} />
}

export default function ChatPage() {
  const [messages, setMessages] = useState<Message[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [docName, setDocName] = useState<string | null>(null)
  const [model, setModel] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)
  const inputRef = useRef<HTMLTextAreaElement>(null)
  const router = useRouter()

  useEffect(() => {
    api.documents.me()
      .then(d => setDocName(d.filename))
      .catch(() => setDocName(null))
    api.models.getPreference()
      .then(p => setModel(`${p.provider} / ${p.model}`))
      .catch(() => {})
  }, [])

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const send = async () => {
    const q = input.trim()
    if (!q || loading) return
    if (!docName) { router.push('/dashboard'); return }

    const userMsg: Message = { id: Date.now().toString(), role: 'user', content: q }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await api.query.ask(q)
      const assistantMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: res.answer,
        meta: { provider: res.provider, model: res.model_used, sources: res.sources },
      }
      setMessages(prev => [...prev, assistantMsg])
    } catch (err: any) {
      setMessages(prev => [...prev, {
        id: (Date.now() + 1).toString(),
        role: 'assistant',
        content: `Error: ${err.message}`,
      }])
    } finally {
      setLoading(false)
      setTimeout(() => inputRef.current?.focus(), 100)
    }
  }

  const onKeyDown = (e: React.KeyboardEvent) => {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send() }
  }

  return (
    <div className="flex flex-col h-[calc(100vh-5rem)] max-w-3xl">
      {/* Header */}
      <div className="mb-6 flex items-start justify-between">
        <div>
          <p className="font-mono text-xs text-slate uppercase tracking-widest mb-2">Consulta RAG</p>
          <h1 className="font-display text-4xl text-ink">Chat</h1>
        </div>
        <div className="text-right">
          {docName ? (
            <div className="flex items-center gap-2 px-3 py-2 bg-ink rounded-sm">
              <FileText size={12} className="text-accent" />
              <span className="font-mono text-xs text-paper truncate max-w-xs">{docName}</span>
            </div>
          ) : (
            <button onClick={() => router.push('/dashboard')}
              className="font-mono text-xs text-accent underline underline-offset-4">
              Sube un documento primero →
            </button>
          )}
          {model && (
            <div className="flex items-center gap-1.5 justify-end mt-2">
              <Cpu size={10} className="text-slate" />
              <span className="font-mono text-xs text-slate">{model}</span>
            </div>
          )}
        </div>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-6 pb-4 pr-2">
        {messages.length === 0 && !loading && (
          <div className="flex flex-col items-center justify-center h-full text-center gap-4 opacity-60">
            <div className="w-14 h-14 bg-mist rounded-full flex items-center justify-center">
              <FileText size={22} className="text-slate" />
            </div>
            <div>
              <p className="font-display text-xl text-ink mb-1">Haz tu primera pregunta</p>
              <p className="font-mono text-xs text-slate">Las respuestas se generan a partir de tu documento</p>
            </div>
            {['¿De qué trata este documento?', '¿Cuáles son los puntos principales?', '¿Qué conclusiones se presentan?'].map(q => (
              <button key={q} onClick={() => { setInput(q); inputRef.current?.focus() }}
                className="px-4 py-2 bg-mist hover:bg-ink hover:text-paper border border-mist hover:border-ink font-mono text-xs rounded-sm transition-all">
                {q}
              </button>
            ))}
          </div>
        )}

        {messages.map((msg, idx) => (
          <div key={msg.id}
            className={`animate-fade-up flex ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            style={{ animationDelay: `${idx * 0.05}s` }}>
            {msg.role === 'user' ? (
              <div className="max-w-lg px-5 py-3 bg-ink text-paper rounded-sm rounded-br-none">
                <p className="font-mono text-sm leading-relaxed">{msg.content}</p>
              </div>
            ) : (
              <div className="max-w-2xl">
                <div className="px-5 py-4 bg-paper border border-mist rounded-sm rounded-bl-none">
                  <div className="prose-answer font-mono text-sm text-ink leading-relaxed whitespace-pre-wrap">
                    {msg.content}
                  </div>
                  {msg.meta && <SourceCard sources={msg.meta.sources} />}
                </div>
                {msg.meta && (
                  <p className="font-mono text-xs text-slate mt-1.5 ml-1">
                    {msg.meta.provider} / {msg.meta.model}
                  </p>
                )}
              </div>
            )}
          </div>
        ))}

        {loading && (
          <div className="flex justify-start animate-fade-in">
            <div className="px-5 py-4 bg-paper border border-mist rounded-sm rounded-bl-none">
              <Dot /><Dot /><Dot />
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="pt-4 border-t border-mist">
        <div className={`flex gap-3 items-end p-3 bg-paper border rounded-sm transition-colors ${loading ? 'border-mist' : 'border-mist focus-within:border-ink'}`}>
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            disabled={loading || !docName}
            placeholder={!docName ? 'Sube un documento para empezar…' : 'Pregunta algo sobre tu documento… (Enter para enviar)'}
            rows={1}
            className="flex-1 resize-none outline-none font-mono text-sm text-ink placeholder-slate bg-transparent leading-relaxed max-h-32"
            style={{ minHeight: '24px' }}
          />
          <button onClick={send} disabled={loading || !input.trim() || !docName}
            className="w-8 h-8 bg-ink text-paper rounded-sm flex items-center justify-center hover:bg-accent transition-colors disabled:opacity-30 flex-shrink-0">
            <Send size={13} />
          </button>
        </div>
        <p className="font-mono text-xs text-slate mt-2">
          Enter para enviar · Shift+Enter para nueva línea
        </p>
      </div>
    </div>
  )
}
