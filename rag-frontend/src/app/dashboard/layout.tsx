'use client'
import { useEffect } from 'react'
import { useRouter, usePathname } from 'next/navigation'
import Link from 'next/link'
import { useAuth } from '@/hooks/useAuth'
import { MessageSquare, FileText, Cpu, BarChart3, LogOut } from 'lucide-react'

const navItems = [
  { href: '/dashboard',       icon: FileText,      label: 'Documento' },
  { href: '/chat',            icon: MessageSquare, label: 'Chat'      },
  { href: '/dashboard/models',icon: Cpu,           label: 'Modelos'   },
  { href: '/dashboard/usage', icon: BarChart3,     label: 'Tokens'    },
]

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth()
  const router = useRouter()
  const pathname = usePathname()

  useEffect(() => {
    if (!loading && !user) router.push('/login')
  }, [user, loading, router])

  if (loading) return (
    <div className="min-h-screen bg-paper flex items-center justify-center">
      <div className="w-6 h-6 border-2 border-ink border-t-transparent rounded-full animate-spin" />
    </div>
  )

  if (!user) return null

  return (
    <div className="min-h-screen flex bg-paper">
      {/* Sidebar */}
      <aside className="w-60 bg-ink flex flex-col py-8 px-5 fixed h-full z-10">
        {/* Logo */}
        <div className="flex items-center gap-3 mb-12">
          <div className="w-7 h-7 bg-accent rounded-sm flex items-center justify-center">
            <span className="text-paper font-display font-bold text-xs">R</span>
          </div>
          <span className="text-paper font-display text-base tracking-wide">RAG</span>
        </div>

        {/* Nav */}
        <nav className="flex-1 space-y-1">
          {navItems.map(({ href, icon: Icon, label }) => {
            const active = pathname === href
            return (
              <Link key={href} href={href}
                className={`flex items-center gap-3 px-3 py-2.5 rounded-sm transition-all text-sm font-mono
                  ${active ? 'bg-accent text-paper' : 'text-slate hover:text-paper hover:bg-white/5'}`}>
                <Icon size={15} />
                {label}
              </Link>
            )
          })}
        </nav>

        {/* User */}
        <div className="border-t border-white/10 pt-5">
          <p className="font-mono text-xs text-slate mb-1 truncate">{user.email}</p>
          <button onClick={logout}
            className="flex items-center gap-2 text-slate hover:text-paper text-xs font-mono transition-colors mt-2">
            <LogOut size={12} /> Salir
          </button>
        </div>
      </aside>

      {/* Content */}
      <main className="ml-60 flex-1 p-10 min-h-screen">
        {children}
      </main>
    </div>
  )
}
