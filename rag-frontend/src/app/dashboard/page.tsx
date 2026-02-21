'use client'
import { useState, useEffect, useCallback } from 'react'
import { api } from '@/lib/api'
import { Upload, FileText, Trash2, CheckCircle, AlertCircle, RefreshCw } from 'lucide-react'

interface DocInfo { doc_id: string; filename: string; user_id: string }

export default function DashboardPage() {
  const [doc, setDoc] = useState<DocInfo | null>(null)
  const [loadingDoc, setLoadingDoc] = useState(true)
  const [uploading, setUploading] = useState(false)
  const [deleting, setDeleting] = useState(false)
  const [dragOver, setDragOver] = useState(false)
  const [message, setMessage] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const fetchDoc = useCallback(async () => {
    try { setDoc(await api.documents.me()) }
    catch { setDoc(null) }
    finally { setLoadingDoc(false) }
  }, [])

  useEffect(() => { fetchDoc() }, [fetchDoc])

  const notify = (type: 'success' | 'error', text: string) => {
    setMessage({ type, text })
    setTimeout(() => setMessage(null), 4000)
  }

  const handleUpload = async (file: File) => {
    const allowed = ['.pdf', '.txt', '.md', '.html', '.csv', '.json', '.py']
    const ext = '.' + file.name.split('.').pop()!.toLowerCase()
    if (!allowed.includes(ext)) { notify('error', `Formato no soportado. Usa: ${allowed.join(', ')}`); return }

    setUploading(true)
    try {
      const res = await api.documents.upload(file)
      notify('success', res.replaced ? `"${file.name}" reemplazó al documento anterior.` : `"${file.name}" indexado en ${res.chunks_stored} chunks.`)
      await fetchDoc()
    } catch (err: any) {
      notify('error', err.message)
    } finally {
      setUploading(false)
    }
  }

  const handleDelete = async () => {
    if (!confirm('¿Eliminar el documento actual?')) return
    setDeleting(true)
    try { await api.documents.delete(); setDoc(null); notify('success', 'Documento eliminado.') }
    catch (err: any) { notify('error', err.message) }
    finally { setDeleting(false) }
  }

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault(); setDragOver(false)
    const file = e.dataTransfer.files[0]
    if (file) handleUpload(file)
  }

  return (
    <div className="max-w-2xl animate-fade-up">
      <div className="mb-10">
        <p className="font-mono text-xs text-slate uppercase tracking-widest mb-2">Gestión</p>
        <h1 className="font-display text-4xl text-ink">Mi Documento</h1>
      </div>

      {/* Toast */}
      {message && (
        <div className={`mb-6 px-4 py-3 flex items-center gap-3 rounded-sm border text-sm font-mono animate-fade-in
          ${message.type === 'success' ? 'bg-green-50 border-green-200 text-green-800' : 'bg-red-50 border-red-200 text-red-700'}`}>
          {message.type === 'success' ? <CheckCircle size={15} /> : <AlertCircle size={15} />}
          {message.text}
        </div>
      )}

      {/* Current doc */}
      {loadingDoc ? (
        <div className="h-24 bg-mist rounded-sm animate-pulse mb-6" />
      ) : doc ? (
        <div className="mb-6 p-5 bg-ink rounded-sm flex items-center justify-between">
          <div className="flex items-center gap-4">
            <div className="w-10 h-10 bg-accent/20 rounded-sm flex items-center justify-center">
              <FileText size={18} className="text-accent" />
            </div>
            <div>
              <p className="text-paper font-mono text-sm font-medium">{doc.filename}</p>
              <p className="text-slate font-mono text-xs mt-0.5">Documento activo</p>
            </div>
          </div>
          <button onClick={handleDelete} disabled={deleting}
            className="p-2 text-slate hover:text-red-400 transition-colors disabled:opacity-50">
            {deleting ? <RefreshCw size={15} className="animate-spin" /> : <Trash2 size={15} />}
          </button>
        </div>
      ) : (
        <div className="mb-6 px-4 py-3 bg-mist border border-mist rounded-sm">
          <p className="text-slate font-mono text-sm">No tienes ningún documento activo. Sube uno abajo.</p>
        </div>
      )}

      {/* Upload zone */}
      <label
        onDragOver={e => { e.preventDefault(); setDragOver(true) }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={`block border-2 border-dashed rounded-sm p-12 text-center cursor-pointer transition-all
          ${dragOver ? 'border-accent bg-accent/5' : 'border-mist hover:border-slate hover:bg-mist/50'}
          ${uploading ? 'pointer-events-none opacity-60' : ''}`}>
        <input type="file" className="hidden" onChange={e => e.target.files?.[0] && handleUpload(e.target.files[0])} />
        {uploading ? (
          <div className="flex flex-col items-center gap-3">
            <RefreshCw size={28} className="text-slate animate-spin" />
            <p className="font-mono text-sm text-slate">Procesando e indexando…</p>
          </div>
        ) : (
          <div className="flex flex-col items-center gap-3">
            <Upload size={28} className="text-slate" />
            <div>
              <p className="font-mono text-sm text-ink font-medium">Arrastra un archivo o haz clic</p>
              <p className="font-mono text-xs text-slate mt-1">PDF, TXT, MD, HTML, CSV, JSON, PY — máx. 50 MB</p>
            </div>
          </div>
        )}
      </label>

      {doc && (
        <p className="mt-4 font-mono text-xs text-slate">
          ⚠ Subir un nuevo archivo <strong>reemplazará</strong> el documento actual automáticamente.
        </p>
      )}
    </div>
  )
}
