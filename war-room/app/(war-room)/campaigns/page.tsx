'use client'
import { useState } from 'react'
import { Plus, Mail, Users, Phone, MoreHorizontal, TrendingUp, Play, Pause, CheckCircle, Trash2, X } from 'lucide-react'

interface Campaign {
  id: string
  name: string
  status: 'Active' | 'Paused' | 'Completed'
  type: 'Email' | 'LinkedIn' | 'Cold Calling' | 'Multi'
  icp: 'H1' | 'H2' | 'H3'
  sent: number
  replies: number
  booked: number
  revenue: string
  change: string
}

const typeIcons: Record<string, React.ReactNode> = {
  Email: <Mail className="w-3.5 h-3.5" style={{ color: '#A855F7' }} />,
  LinkedIn: <Users className="w-3.5 h-3.5" style={{ color: '#22D3EE' }} />,
  'Cold Calling': <Phone className="w-3.5 h-3.5" style={{ color: '#10B981' }} />,
  Multi: <span className="text-xs font-bold" style={{ color: '#3B82F6' }}>MC</span>,
}
const statusColors: Record<string, string> = { Active: '#10B981', Paused: '#F59E0B', Completed: '#666' }
const icpColors: Record<string, string> = { H1: '#A855F7', H2: '#22D3EE', H3: '#3B82F6' }

// ── Actions Dropdown ─────────────────────────────────────────────────────────
function ActionsMenu({ campaign, onAction }: { campaign: Campaign; onAction: (id: string, action: string) => void }) {
  const [open, setOpen] = useState(false)

  const items = [
    { label: 'Start', icon: <Play className="w-3.5 h-3.5" />, action: 'start', color: '#10B981' },
    { label: 'Pause', icon: <Pause className="w-3.5 h-3.5" />, action: 'pause', color: '#F59E0B' },
    { label: 'Complete', icon: <CheckCircle className="w-3.5 h-3.5" />, action: 'complete', color: '#A855F7' },
    { label: 'Delete', icon: <Trash2 className="w-3.5 h-3.5" />, action: 'delete', color: '#EF4444', divider: true },
  ]

  const isDisabled = (action: string) => {
    if (action === 'start') return campaign.status === 'Active'
    if (action === 'pause') return campaign.status === 'Paused' || campaign.status === 'Completed'
    if (action === 'complete') return campaign.status === 'Completed'
    return false
  }

  return (
    <div className="relative">
      <button
        onClick={(e) => { e.stopPropagation(); setOpen(!open) }}
        className="btn-icon p-1.5"
      >
        <MoreHorizontal className="w-3.5 h-3.5" />
      </button>
      {open && (
        <>
          <div className="fixed inset-0 z-10" onClick={() => setOpen(false)} />
          <div
            className="absolute right-0 top-full mt-1 z-20 w-40 rounded-xl py-1 shadow-xl"
            style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.08)' }}
          >
            {items.map((item, i) => (
              <div key={item.action}>
                {i > 0 && item.divider && (
                  <div className="border-t mx-2 my-1" style={{ borderColor: 'rgba(255,255,255,0.06)' }} />
                )}
                <button
                  onClick={(e) => {
                    e.stopPropagation()
                    if (!isDisabled(item.action)) {
                      onAction(campaign.id, item.action)
                      setOpen(false)
                    }
                  }}
                  disabled={isDisabled(item.action)}
                  className="w-full flex items-center gap-2.5 px-3 py-2 text-sm transition-colors disabled:opacity-30 hover:bg-white/5"
                  style={{ color: item.color }}
                >
                  {item.icon}
                  {item.label}
                  {isDisabled(item.action) && (
                    <span className="text-xs text-white/20 ml-auto">current</span>
                  )}
                </button>
              </div>
            ))}
          </div>
        </>
      )}
    </div>
  )
}

// ── Page ─────────────────────────────────────────────────────────────────────
export default function CampaignsPage() {
  const [campaigns, setCampaigns] = useState<Campaign[]>([
    { id: '1', name: 'Q2 SaaS Founder Push', status: 'Active', type: 'Email', icp: 'H1', sent: 4820, replies: 612, booked: 47, revenue: '£94K', change: '+18%' },
    { id: '2', name: 'LinkedIn VP Outreach', status: 'Active', type: 'LinkedIn', icp: 'H1', sent: 1204, replies: 241, booked: 28, revenue: '£56K', change: '+24%' },
    { id: '3', name: 'Cold Calling — Enterprise', status: 'Paused', type: 'Cold Calling', icp: 'H1', sent: 340, replies: 89, booked: 12, revenue: '£36K', change: '+5%' },
    { id: '4', name: 'H2 Nurture Sequence', status: 'Active', type: 'Email', icp: 'H2', sent: 2108, replies: 198, booked: 14, revenue: '£28K', change: '+9%' },
    { id: '5', name: 'Re-engagement — Dormant', status: 'Completed', type: 'Email', icp: 'H3', sent: 5621, replies: 234, booked: 6, revenue: '£12K', change: '+2%' },
    { id: '6', name: 'Event Follow-Up — SaaS North', status: 'Active', type: 'Multi', icp: 'H1', sent: 287, replies: 78, booked: 19, revenue: '£57K', change: '+31%' },
  ])
  const [tab, setTab] = useState('All')
  const [notification, setNotification] = useState<string | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newType, setNewType] = useState<Campaign['type']>('Email')
  const [newIcp, setNewIcp] = useState<Campaign['icp']>('H1')

  const handleCreate = () => {
    if (!newName.trim()) return
    const id = Date.now().toString()
    setCampaigns(prev => [{
      id,
      name: newName,
      status: 'Active',
      type: newType,
      icp: newIcp,
      sent: 0,
      replies: 0,
      booked: 0,
      revenue: '£0',
      change: 'New',
    }, ...prev])
    setShowCreate(false)
    setNewName('')
    setNewType('Email')
    setNewIcp('H1')
    showNotif(`"${newName}" created`)
  }

  const tabs = ['All', 'Active', 'Paused', 'Completed']
  const filtered = tab === 'All' ? campaigns : campaigns.filter(c => c.status === tab)

  const handleAction = (id: string, action: string) => {
    setCampaigns(prev => {
      if (action === 'delete') {
        const name = campaigns.find(c => c.id === id)?.name
        showNotif(`"${name}" deleted`)
        return prev.filter(c => c.id !== id)
      }
      const statusMap: Record<string, Campaign['status']> = {
        start: 'Active',
        pause: 'Paused',
        complete: 'Completed',
      }
      const newStatus = statusMap[action]
      const name = campaigns.find(c => c.id === id)?.name
      showNotif(`"${name}" → ${newStatus}`)
      return prev.map(c => c.id === id ? { ...c, status: newStatus } : c)
    })
  }

  const showNotif = (msg: string) => {
    setNotification(msg)
    setTimeout(() => setNotification(null), 2500)
  }

  return (
    <div>
      {/* Notification toast */}
      {notification && (
        <div
          className="fixed bottom-6 right-6 z-50 px-4 py-3 rounded-xl text-sm font-medium shadow-xl animate-in slide-in-from-bottom-2"
          style={{ background: '#1A1A24', border: '1px solid rgba(168,85,247,0.4)', color: '#A855F7' }}
        >
          {notification}
        </div>
      )}

      <div className="page-header">
        <div><h1 className="page-title">Campaigns</h1><p className="page-subtitle">{campaigns.filter(c => c.status === 'Active').length} active campaigns</p></div>
        <div className="flex items-center gap-3">
          <select className="input-field w-40 text-sm"><option>All time</option><option>Last 30 days</option><option>This quarter</option></select>
          <button className="btn-primary flex items-center gap-2" onClick={() => setShowCreate(true)}><Plus className="w-4 h-4" />Create Campaign</button>
        </div>
      </div>

      <div className="flex items-center gap-1 mb-6 border-b border-border-subtle">
        {tabs.map(t => (
          <button key={t} onClick={() => setTab(t)} className="px-4 py-2.5 text-sm font-medium transition-all duration-150 relative" style={{ color: tab === t ? '#A855F7' : 'rgba(255,255,255,0.45)' }}>
            {t}
            {t === 'Active' && campaigns.filter(c => c.status === 'Active').length > 0 && (
              <span className="ml-1.5 text-xs px-1.5 py-0.5 rounded-full font-bold" style={{ background: 'rgba(16,185,129,0.15)', color: '#10B981' }}>
                {campaigns.filter(c => c.status === 'Active').length}
              </span>
            )}
            {tab === t && <div className="absolute bottom-0 left-0 right-0 h-0.5 rounded-t" style={{ background: '#A855F7' }} />}
          </button>
        ))}
      </div>

      <div className="card overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-border-subtle">
              <th className="table-header table-cell text-left">Campaign</th>
              <th className="table-header table-cell text-left">Status</th>
              <th className="table-header table-cell text-left">Type</th>
              <th className="table-header table-cell text-left">ICP</th>
              <th className="table-header table-cell text-right">Sent</th>
              <th className="table-header table-cell text-right">Replies</th>
              <th className="table-header table-cell text-right">Calls Booked</th>
              <th className="table-header table-cell text-right">Revenue</th>
              <th className="table-header table-cell text-right">Change</th>
              <th className="table-header table-cell text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(c => (
              <tr key={c.id} className="table-row">
                <td className="table-cell"><p className="font-medium">{c.name}</p></td>
                <td className="table-cell">
                  <span className="badge text-xs" style={{ background: `${statusColors[c.status]}22`, color: statusColors[c.status] }}>
                    {c.status}
                  </span>
                </td>
                <td className="table-cell"><span className="flex items-center gap-1.5 text-xs text-white/50">{typeIcons[c.type]}{c.type}</span></td>
                <td className="table-cell">
                  <span className="badge text-xs" style={{ background: `${icpColors[c.icp]}22`, color: icpColors[c.icp] }}>{c.icp}</span>
                </td>
                <td className="table-cell text-right font-medium">{c.sent.toLocaleString()}</td>
                <td className="table-cell text-right font-medium text-white/70">{c.replies.toLocaleString()}</td>
                <td className="table-cell text-right font-medium text-accent-cyan">{c.booked}</td>
                <td className="table-cell text-right font-semibold" style={{ color: '#10B981' }}>{c.revenue}</td>
                <td className="table-cell text-right">
                  <span className="flex items-center justify-end gap-0.5 text-xs font-medium" style={{ color: '#10B981' }}>
                    <TrendingUp className="w-3 h-3" />{c.change}
                  </span>
                </td>
                <td className="table-cell text-right">
                  <ActionsMenu campaign={c} onAction={handleAction} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <div className="py-16 text-center text-white/30 text-sm">No campaigns in this category</div>
        )}
      </div>

      {/* Create Campaign Modal */}
      {showCreate && (
        <>
          <div className="fixed inset-0 z-40" onClick={() => setShowCreate(false)} />
          <div className="fixed inset-0 z-50 flex items-center justify-center p-4">
            <div
              className="w-full max-w-md rounded-2xl p-6 shadow-2xl"
              style={{ background: '#14141E', border: '1px solid rgba(255,255,255,0.08)' }}
            >
              <div className="flex items-center justify-between mb-5">
                <h2 className="text-lg font-bold text-white">Create Campaign</h2>
                <button onClick={() => setShowCreate(false)} className="text-white/30 hover:text-white/60">
                  <X className="w-5 h-5" />
                </button>
              </div>
              <div className="space-y-4">
                <div>
                  <label className="text-xs text-white/40 mb-1.5 block">Campaign Name</label>
                  <input
                    className="input-field w-full"
                    placeholder="e.g. Q3 SaaS Founder Outreach"
                    value={newName}
                    onChange={e => setNewName(e.target.value)}
                    autoFocus
                    onKeyDown={e => e.key === 'Enter' && handleCreate()}
                  />
                </div>
                <div>
                  <label className="text-xs text-white/40 mb-1.5 block">Channel</label>
                  <div className="grid grid-cols-2 gap-2">
                    {(['Email', 'LinkedIn', 'Cold Calling', 'Multi'] as Campaign['type'][]).map(t => (
                      <button
                        key={t}
                        onClick={() => setNewType(t)}
                        className="py-2 rounded-lg border text-sm font-medium transition-all"
                        style={{
                          borderColor: newType === t ? '#A855F7' : 'rgba(255,255,255,0.08)',
                          background: newType === t ? 'rgba(168,85,247,0.12)' : 'transparent',
                          color: newType === t ? '#A855F7' : 'rgba(255,255,255,0.5)',
                        }}
                      >
                        {typeIcons[t] && <span className="mr-1.5">{typeIcons[t]}</span>}{t}
                      </button>
                    ))}
                  </div>
                </div>
                <div>
                  <label className="text-xs text-white/40 mb-1.5 block">Target ICP</label>
                  <div className="grid grid-cols-3 gap-2">
                    {(['H1', 'H2', 'H3'] as Campaign['icp'][]).map(t => (
                      <button
                        key={t}
                        onClick={() => setNewIcp(t)}
                        className="py-2 rounded-lg border text-sm font-bold transition-all"
                        style={{
                          borderColor: newIcp === t ? icpColors[t] : 'rgba(255,255,255,0.08)',
                          background: newIcp === t ? `${icpColors[t]}18` : 'transparent',
                          color: newIcp === t ? icpColors[t] : 'rgba(255,255,255,0.5)',
                        }}
                      >
                        {t}
                      </button>
                    ))}
                  </div>
                </div>
                <button
                  onClick={handleCreate}
                  disabled={!newName.trim()}
                  className="w-full py-3 rounded-xl text-sm font-semibold text-white disabled:opacity-40"
                  style={{ background: 'linear-gradient(135deg, #A855F7, #6366F1)' }}
                >
                  Create Campaign
                </button>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  )
}
