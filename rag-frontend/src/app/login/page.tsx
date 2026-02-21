'use client'
import { useState } from 'react'
import Link from 'next/link'
import { useAuth } from '@/hooks/useAuth'
import { Eye, EyeOff, ArrowRight } from 'lucide-react'

export default function LoginPage() {
  const { login } = useAuth()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPass, setShowPass] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(''); setLoading(true)
    try { await login(email, password) }
    catch (err: any) { setError(err.message) }
    finally { setLoading(false) }
  }

  return (
    <div className="min-h-screen flex">
      {/* Left panel */}
      <div className="hidden lg:flex w-1/2 bg-ink flex-col justify-between p-16 relative overflow-hidden">
        <div className="absolute inset-0 opacity-5"
          style={{ backgroundImage: 'repeating-linear-gradient(0deg, transparent, transparent 40px, #F5F0E8 40px, #F5F0E8 41px), repeating-linear-gradient(90deg, transparent, transparent 40px, #F5F0E8 40px, #F5F0E8 41px)' }} />
        <div className="relative z-10">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 bg-accent rounded-sm flex items-center justify-center">
              <span className="text-paper font-display font-bold text-sm">R</span>
            </div>
            <span className="text-paper font-display text-lg tracking-wide">RAG</span>
          </div>
        </div>
        <div className="relative z-10">
          <p className="text-slate font-mono text-xs uppercase tracking-widest mb-6">Document Intelligence</p>
          <h2 className="font-display text-5xl text-paper leading-tight mb-6">
            Ask anything.<br />
            <span className="text-accent">Get answers.</span>
          </h2>
          <p className="text-slate text-sm leading-relaxed max-w-xs">
            Upload your documents and converse with them using the world's most capable AI models.
          </p>
        </div>
        <div className="relative z-10 flex gap-6">
          {['Claude', 'Gemini', 'GPT-4', 'Llama'].map(m => (
            <span key={m} className="text-slate font-mono text-xs">{m}</span>
          ))}
        </div>
      </div>

      {/* Right panel */}
      <div className="w-full lg:w-1/2 flex items-center justify-center p-8">
        <div className="w-full max-w-sm animate-fade-up">
          <div className="mb-10">
            <p className="font-mono text-xs text-slate uppercase tracking-widest mb-3">Bienvenido</p>
            <h1 className="font-display text-4xl text-ink">Iniciar sesión</h1>
          </div>

          {error && (
            <div className="mb-6 px-4 py-3 bg-red-50 border border-red-200 rounded-sm">
              <p className="text-red-700 text-sm font-mono">{error}</p>
            </div>
          )}

          <form onSubmit={submit} className="space-y-5">
            <div>
              <label className="block font-mono text-xs text-slate uppercase tracking-wider mb-2">Email</label>
              <input
                type="email" value={email} onChange={e => setEmail(e.target.value)} required
                className="w-full px-4 py-3 bg-mist border border-mist focus:border-ink focus:bg-paper outline-none transition-all text-ink font-mono text-sm rounded-sm"
                placeholder="tu@email.com"
              />
            </div>
            <div>
              <label className="block font-mono text-xs text-slate uppercase tracking-wider mb-2">Contraseña</label>
              <div className="relative">
                <input
                  type={showPass ? 'text' : 'password'} value={password} onChange={e => setPassword(e.target.value)} required
                  className="w-full px-4 py-3 bg-mist border border-mist focus:border-ink focus:bg-paper outline-none transition-all text-ink font-mono text-sm rounded-sm pr-12"
                  placeholder="••••••••"
                />
                <button type="button" onClick={() => setShowPass(!showPass)}
                  className="absolute right-4 top-1/2 -translate-y-1/2 text-slate hover:text-ink transition-colors">
                  {showPass ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            <button type="submit" disabled={loading}
              className="w-full py-3 bg-ink text-paper font-mono text-sm uppercase tracking-wider flex items-center justify-center gap-2 hover:bg-accent transition-colors duration-200 disabled:opacity-50 rounded-sm">
              {loading ? <span className="w-4 h-4 border-2 border-paper border-t-transparent rounded-full animate-spin" /> : <>Entrar <ArrowRight size={14} /></>}
            </button>
          </form>

          <p className="mt-8 text-center text-sm text-slate">
            ¿Sin cuenta?{' '}
            <Link href="/register" className="text-ink underline underline-offset-4 hover:text-accent transition-colors font-medium">
              Regístrate
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
