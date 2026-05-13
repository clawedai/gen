'use client'
import { useState, useMemo, useEffect, useCallback, useRef } from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import {
  BarChart3, Database, Mail, Megaphone, Zap, CheckSquare,
  UserCircle, BookOpen, Settings, ChevronLeft, ChevronRight,
  PlusCircle, Target, X, Bell, SlidersHorizontal, Filter,
} from 'lucide-react'

// ─── Types ────────────────────────────────────────────────────────────────────

interface Notification {
  id: string
  deal_id: string
  notification_type: string
  title: string
  body: string
  is_read: boolean
  created_at: string
  metadata: {
    reply_text?: string
    contact_name?: string
    company_name?: string
  }
}

const PIPELINE_STAGES = [
  'New',
  'Opened',
  'Replied',
  'Qualified',
  'Opportunity',
  'Booked',
] as const

type PipelineStage = typeof PIPELINE_STAGES[number]

const DEFAULT_ORG_ID = '00000000-0000-0000-0000-000000000001'
const VQUIL_BASE = (process.env.NEXT_PUBLIC_VQUIL_API_URL || 'http://localhost:8008')

interface SidebarProps {
  collapsed: boolean
  onToggle: () => void
}

const navItems = [
  { href: '/icp-reports',    label: 'ICP Reports',       icon: BarChart3,    color: '#A855F7' },
  { href: '/icp-config',  label: 'ICP Config',         icon: SlidersHorizontal, color: '#A78BFA' },
  { href: '/unprocessed',    label: 'Unprocessed',        icon: Database,    color: '#C084FC' },
  { href: '/rival-ops',      label: 'Rival Ops',           icon: Zap,         color: '#F59E0B' },
  { href: '/sequences',      label: 'Outbound Sequences', icon: Mail,        color: '#22D3EE' },
  { href: '/campaigns',      label: 'Campaigns',          icon: Megaphone,   color: '#3B82F6' },
  { href: '/tasks',          label: 'Task Board',          icon: CheckSquare, color: '#10B981' },
  { href: '/contacts',       label: 'Contacts',             icon: UserCircle, color: '#A855F7' },
  { href: '/leads',          label: 'Leads',                icon: UserCircle, color: '#10B981' },
  { href: '/scripts',        label: 'Scripts Library',     icon: BookOpen,   color: '#C084FC' },
  { href: '/settings',       label: 'Settings',             icon: Settings,   color: '#22D3EE' },
]

export default function Sidebar({ collapsed, onToggle }: SidebarProps) {
  const pathname = usePathname()
  const [showNewDeal, setShowNewDeal] = useState(false)
  const [dealCompany, setDealCompany] = useState('')
  const [dealEmail, setDealEmail] = useState('')
  const [dealTier, setDealTier] = useState('H3')
  const [dealValue, setDealValue] = useState(1000)
  const [adding, setAdding] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [notifPanelOpen, setNotifPanelOpen] = useState(false)
  const [notifications, setNotifications] = useState<Notification[]>([])
  const [unreadCount, setUnreadCount] = useState(0)
  const panelRef = useRef<HTMLDivElement>(null)

  const fetchNotifications = useCallback(async () => {
    try {
      const res = await fetch(VQUIL_BASE + '/api/notifications?org_id=' + DEFAULT_ORG_ID)
      if (res.ok) {
        const data = await res.json()
        setNotifications((data.notifications || data || []).slice(0, 5))
      }
    } catch {}
    try {
      const res = await fetch(VQUIL_BASE + '/api/notifications/badge?org_id=' + DEFAULT_ORG_ID)
      if (res.ok) {
        const data = await res.json()
        setUnreadCount(data.unread_count ?? 0)
      }
    } catch {}
  }, [])

  useEffect(() => {
    fetchNotifications()
    const interval = setInterval(fetchNotifications, 30000)
    return () => clearInterval(interval)
  }, [fetchNotifications])

  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (panelRef.current && !panelRef.current.contains(e.target as Node)) {
        setNotifPanelOpen(false)
      }
    }
    if (notifPanelOpen) {
      document.addEventListener('mousedown', handleClickOutside)
    } else {
      document.removeEventListener('mousedown', handleClickOutside)
    }
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [notifPanelOpen])

  const handleAssignStage = async (notification: Notification, stage: string) => {
    try {
      await fetch('/api/deals', {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: notification.deal_id, stage }),
      })
      await fetch(VQUIL_BASE + '/api/notifications/' + notification.id + '/read', {
        method: 'PUT',
      })
      setNotifications(prev => prev.filter(n => n.id !== notification.id))
      setUnreadCount(prev => Math.max(0, prev - 1))
      setNotifPanelOpen(false)
    } catch {}
  }

  const handleAddDeal = async () => {
    if (!dealCompany.trim()) return
    setAdding(true)
    try {
      const res = await fetch('/api/deals', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_name: dealCompany,
          contact_email: dealEmail || null,
          icp_tier: dealTier,
          deal_value_gbp: dealValue,
          stage: 'New',
          source: 'manual',
        }),
      })
      if (res.ok) {
        setShowNewDeal(false)
        setDealCompany('')
        setDealEmail('')
        setDealTier('H3')
        setDealValue(1000)
        setToast('Deal added')
        setTimeout(() => setToast(null), 2500)
      }
    } catch {}
    setAdding(false)
  }

  const items = useMemo(() => navItems.map(navItem => {
    const active = pathname === navItem.href
    return (
      <Link
        key={navItem.href}
        href={navItem.href}
        title={navItem.href}
        className="flex items-center rounded-lg transition-all duration-150"
        style={{
          background: active ? 'rgba(168,85,247,0.12)' : 'transparent',
          padding: '10px 12px',
          borderLeft: active ? `2px solid ${navItem.color}` : '2px solid transparent',
        }}
      >
        <navItem.icon
          className="w-[18px] h-[18px] shrink-0 transition-colors"
          style={{ color: active ? navItem.color : 'rgba(255,255,255,0.4)' }}
        />
        <span
          className="ml-3 text-sm font-medium whitespace-nowrap transition-colors"
          style={{ color: active ? '#fff' : 'rgba(255,255,255,0.5)' }}
        >
          {navItem.label}
        </span>
        {active && (
          <div className="ml-auto w-1.5 h-1.5 rounded-full" style={{ background: navItem.color }} />
        )}
      </Link>
    )
  }), [pathname])

  return (
    <aside
      className="relative flex flex-col h-screen shrink-0 transition-all duration-300 ease-in-out"
      style={{
        width: collapsed ? '64px' : '240px',
        background: '#0A0A10',
        borderRight: '1px solid rgba(255,255,255,0.05)',
      }}
    >
      {/* Logo */}
      <div
        className="flex items-center h-16 px-4 border-b"
        style={{ borderColor: 'rgba(255,255,255,0.05)' }}
      >
        <div
          className="flex items-center justify-center rounded-xl w-9 h-9 shrink-0"
          style={{ background: 'linear-gradient(135deg, #A855F7, #9333EA)' }}
        >
          <Target className="w-5 h-5 text-white" />
        </div>
        {!collapsed && (
          <span className="ml-3 font-bold text-white text-sm tracking-wide">
            WAR ROOM
          </span>
        )}
      </div>

      {/* Notification Bell */}
      {!collapsed && (
        <div className="px-2 py-2 border-b" style={{ borderColor: 'rgba(255,255,255,0.05)' }}>
          <button
            onClick={() => setNotifPanelOpen(v => !v)}
            aria-label="Notifications"
            title="Notifications"
            className="relative w-full flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all duration-150"
            style={{
              background: notifPanelOpen ? 'rgba(168,85,247,0.12)' : 'transparent',
              border: notifPanelOpen ? '1px solid rgba(168,85,247,0.25)' : '1px solid transparent',
            }}
          >
            <div className="relative">
              <Bell className="w-[18px] h-[18px]" style={{ color: notifPanelOpen ? '#A855F7' : 'rgba(255,255,255,0.4)' }} />
              {unreadCount > 0 && (
                <span
                  className="absolute -top-1.5 -right-1.5 min-w-[16px] h-4 flex items-center justify-center rounded-full text-[10px] font-bold text-white"
                  style={{ background: '#EF4444', padding: '0 3px' }}
                >
                  {unreadCount > 9 ? '9+' : unreadCount}
                </span>
              )}
            </div>
            <span
              className="text-sm font-medium"
              style={{ color: notifPanelOpen ? '#fff' : 'rgba(255,255,255,0.5)' }}
            >
              Notifications
            </span>
            {unreadCount > 0 && (
              <div className="ml-auto w-1.5 h-1.5 rounded-full" style={{ background: '#EF4444' }} />
            )}
          </button>

          {/* Floating Notification Panel */}
          {notifPanelOpen && (
            <div
              ref={panelRef}
              className="mt-2 rounded-xl overflow-hidden"
              style={{
                background: '#1A1A24',
                border: '1px solid rgba(255,255,255,0.1)',
                boxShadow: '0 8px 32px rgba(0,0,0,0.5)',
              }}
            >
              <div
                className="flex items-center justify-between px-4 py-3 border-b"
                style={{ borderColor: 'rgba(255,255,255,0.06)' }}
              >
                <span className="text-sm font-semibold text-white">Notifications</span>
                <button
                  onClick={() => setNotifPanelOpen(false)}
                  className="text-white/30 hover:text-white/60 transition-colors"
                >
                  <X className="w-4 h-4" />
                </button>
              </div>
              <div className="max-h-80 overflow-y-auto">
                {notifications.length === 0 ? (
                  <div className="px-4 py-8 text-center text-sm text-white/30">
                    No notifications yet
                  </div>
                ) : (
                  notifications.map(n => (
                    <div
                      key={n.id}
                      className="px-4 py-3 border-b last:border-b-0"
                      style={{ borderColor: 'rgba(255,255,255,0.04)' }}
                    >
                      <div className="flex items-start gap-2">
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center gap-2 mb-0.5">
                            {n.notification_type === 'reply_received' && (
                              <span className="badge text-[10px] px-1.5 py-0.5" style={{ background: 'rgba(16,185,129,0.15)', color: '#10B981' }}>
                                Reply
                              </span>
                            )}
                            <span className="text-xs font-medium text-white truncate">{n.title}</span>
                          </div>
                          <p className="text-xs text-white/40 truncate">{n.body}</p>
                          <p className="text-[10px] text-white/20 mt-0.5">
                            {new Date(n.created_at).toLocaleString()}
                          </p>
                        </div>
                      </div>
                      {n.notification_type === 'reply_received' && (
                        <div className="mt-2 flex items-center gap-2">
                          <select
                            className="flex-1 rounded-lg px-2 py-1 text-xs text-white outline-none"
                            style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.1)' }}
                            onChange={e => {
                              if (e.target.value) handleAssignStage(n, e.target.value)
                            }}
                            defaultValue=""
                          >
                            <option value="">Assign stage...</option>
                            {PIPELINE_STAGES.map(s => (
                              <option key={s} value={s}>{s}</option>
                            ))}
                          </select>
                        </div>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Nav */}
      <nav className="flex-1 py-3 overflow-y-auto space-y-0.5 px-2">
        {items}
      </nav>

      {/* Toggle */}
      <button
        onClick={onToggle}
        className="absolute -right-3 top-20 w-6 h-6 rounded-full flex items-center justify-center transition-all duration-150 hover:scale-110"
        style={{
          background: '#1A1A24',
          border: '1px solid rgba(255,255,255,0.1)',
          boxShadow: '0 2px 8px rgba(0,0,0,0.4)',
        }}
      >
        {collapsed ? (
          <ChevronRight className="w-3 h-3 text-white/50" />
        ) : (
          <ChevronLeft className="w-3 h-3 text-white/50" />
        )}
      </button>

      {/* Bottom: New Deal */}
      {!collapsed && (
        <div className="p-3 border-t relative" style={{ borderColor: 'rgba(255,255,255,0.05)' }}>
          <button
            onClick={() => setShowNewDeal(!showNewDeal)}
            className="btn-primary w-full flex items-center justify-center gap-2 text-sm"
          >
            <PlusCircle className="w-4 h-4" />
            New Deal
          </button>

          {/* New Deal Modal */}
          {showNewDeal && (
            <>
              <div className="fixed inset-0 z-40" onClick={() => setShowNewDeal(false)} />
              <div
                className="absolute bottom-full left-0 right-0 z-50 mb-2 rounded-xl p-4 shadow-2xl"
                style={{ background: '#1A1A24', border: '1px solid rgba(168,85,247,0.3)' }}
              >
                <div className="flex items-center justify-between mb-3">
                  <p className="text-sm font-semibold text-white">Add New Deal</p>
                  <button onClick={() => setShowNewDeal(false)} className="text-white/30 hover:text-white/60">
                    <X className="w-4 h-4" />
                  </button>
                </div>
                <div className="space-y-2">
                  <input
                    className="input-field w-full text-sm"
                    placeholder="Company name"
                    value={dealCompany}
                    onChange={e => setDealCompany(e.target.value)}
                    autoFocus
                  />
                  <input
                    className="input-field w-full text-sm"
                    placeholder="Contact email (optional)"
                    value={dealEmail}
                    onChange={e => setDealEmail(e.target.value)}
                  />
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      className="input-field text-sm"
                      value={dealTier}
                      onChange={e => setDealTier(e.target.value)}
                    >
                      <option value="H1">H1 — Tier 1</option>
                      <option value="H2">H2 — Tier 2</option>
                      <option value="H3">H3 — Tier 3</option>
                    </select>
                    <input
                      type="number"
                      className="input-field text-sm"
                      placeholder="Value (GBP)"
                      value={dealValue}
                      onChange={e => setDealValue(Number(e.target.value))}
                      min={0}
                    />
                  </div>
                  <button
                    onClick={handleAddDeal}
                    disabled={adding || !dealCompany.trim()}
                    className="w-full py-2 rounded-lg text-sm font-semibold text-white disabled:opacity-40"
                    style={{ background: 'linear-gradient(135deg, #A855F7, #6366F1)' }}
                  >
                    {adding ? 'Adding...' : 'Add Deal'}
                  </button>
                </div>
              </div>
            </>
          )}

          {/* Toast */}
          {toast && (
            <div
              className="absolute bottom-full left-0 right-0 z-50 mb-14 px-4 py-2 rounded-lg text-xs font-medium text-center"
              style={{ background: 'rgba(16,185,129,0.15)', color: '#10B981', border: '1px solid rgba(16,185,129,0.3)' }}
            >
              {toast}
            </div>
          )}
        </div>
      )}
    </aside>
  )
}
