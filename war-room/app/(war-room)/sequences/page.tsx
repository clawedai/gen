'use client'
import { useState } from 'react'
import { Plus, Mail, MessageSquare, TrendingUp, TrendingDown, Edit3, Play, Pause, Copy } from 'lucide-react'

const sequences = [
  { id: 1, name: 'SaaS Founders — Discovery', type: 'Email', status: 'Active', icp: 'H1', sent: 1247, replies: 186, positive: 42, booked: 18, changes: { sent: '+12%', replies: '+8%', positive: '+3%', booked: '+2%' } },
  { id: 2, name: 'VP Sales — Multi-Channel', type: 'Multi', status: 'Active', icp: 'H1', sent: 832, replies: 94, positive: 28, booked: 11, changes: { sent: '+5%', replies: '+12%', positive: '+7%', booked: '+4%' } },
  { id: 3, name: 'CTO Cold Outreach', type: 'Email', status: 'Paused', icp: 'H2', sent: 2104, replies: 158, positive: 31, booked: 9, changes: { sent: '+2%', replies: '-3%', positive: '-1%', booked: '0%' } },
  { id: 4, name: 'LinkedIn DM — Engaged Prospects', type: 'DM', status: 'Active', icp: 'H2', sent: 589, replies: 142, positive: 37, booked: 14, changes: { sent: '+18%', replies: '+9%', positive: '+5%', booked: '+6%' } },
  { id: 5, name: 'Warm Leads — Follow Up', type: 'Email', status: 'Draft', icp: 'H3', sent: 0, replies: 0, positive: 0, booked: 0, changes: { sent: '—', replies: '—', positive: '—', booked: '—' } },
  { id: 6, name: 'Enterprise — Decision Makers', type: 'Multi', status: 'Active', icp: 'H1', sent: 341, replies: 67, positive: 22, booked: 9, changes: { sent: '+22%', replies: '+15%', positive: '+8%', booked: '+11%' } },
]

const icpColors: Record<string, string> = { H1: '#A855F7', H2: '#22D3EE', H3: '#3B82F6' }
const statusColors: Record<string, string> = { Active: '#10B981', Paused: '#F59E0B', Draft: '#666' }
const ChangeIndicator = ({ value }: { value: string }) => {
  if (value === '0%' || value === '—') return <span className="text-xs text-white/30">{value}</span>
  const positive = !value.startsWith('-')
  return <span className="flex items-center gap-0.5 text-xs font-medium" style={{ color: positive ? '#10B981' : '#EF4444' }}>{positive ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}{value}</span>
}

export default function SequencesPage() {
  const [activeTab, setActiveTab] = useState('All')
  const tabs = ['All', 'Active', 'Paused', 'Draft']
  const filtered = activeTab === 'All' ? sequences : sequences.filter(s => s.status === activeTab)

  return (
    <div>
      <div className="page-header">
        <div><h1 className="page-title">Outbound Sequences</h1><p className="page-subtitle">{sequences.filter(s => s.status === 'Active').length} active sequences · {sequences.length} total</p></div>
        <button className="btn-primary flex items-center gap-2"><Plus className="w-4 h-4" />Create New Sequence</button>
      </div>
      <div className="flex items-center gap-1 mb-6 border-b border-border-subtle">
        {tabs.map(tab => (
          <button key={tab} onClick={() => setActiveTab(tab)} className="px-4 py-2.5 text-sm font-medium transition-all duration-150 relative" style={{ color: activeTab === tab ? '#A855F7' : 'rgba(255,255,255,0.45)' }}>
            {tab}{activeTab === tab && <div className="absolute bottom-0 left-0 right-0 h-0.5 rounded-t" style={{ background: '#A855F7' }} />}
          </button>
        ))}
      </div>
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {filtered.map(seq => (
          <div key={seq.id} className="card-hover p-5">
            <div className="flex items-start justify-between mb-4">
              <div className="flex items-center gap-3">
                <div className="w-9 h-9 rounded-lg flex items-center justify-center" style={{ background: seq.type === 'Email' ? 'rgba(168,85,247,0.15)' : seq.type === 'DM' ? 'rgba(34,211,238,0.15)' : 'rgba(59,130,246,0.15)' }}>
                  {seq.type === 'Email' ? <Mail className="w-4 h-4" style={{ color: '#A855F7' }} /> : seq.type === 'DM' ? <MessageSquare className="w-4 h-4" style={{ color: '#22D3EE' }} /> : <span className="text-xs font-bold" style={{ color: '#3B82F6' }}>MC</span>}
                </div>
                <div>
                  <p className="font-semibold text-sm">{seq.name}</p>
                  <div className="flex items-center gap-2 mt-0.5">
                    <span className="badge text-xs" style={{ background: `${statusColors[seq.status]}22`, color: statusColors[seq.status] }}>{seq.status}</span>
                    <span className="badge text-xs" style={{ background: `${icpColors[seq.icp]}22`, color: icpColors[seq.icp] }}>{seq.icp}</span>
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-1">
                <button className="btn-icon p-1.5"><Edit3 className="w-3.5 h-3.5" /></button>
                <button className="btn-icon p-1.5">{seq.status === 'Active' ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5" />}</button>
                <button className="btn-icon p-1.5"><Copy className="w-3.5 h-3.5" /></button>
              </div>
            </div>
            <div className="grid grid-cols-4 gap-3">
              {[{ l: 'Sent', v: seq.sent.toLocaleString(), c: seq.changes.sent }, { l: 'Replies', v: seq.replies.toLocaleString(), c: seq.changes.replies }, { l: 'Positive', v: seq.positive.toLocaleString(), c: seq.changes.positive }, { l: 'Booked', v: seq.booked.toLocaleString(), c: seq.changes.booked }].map(stat => (
                <div key={stat.l} className="text-center p-2 rounded-lg" style={{ background: 'rgba(255,255,255,0.03)' }}>
                  <p className="text-xs text-white/30 mb-1">{stat.l}</p>
                  <p className="text-sm font-bold">{stat.v}</p>
                  <ChangeIndicator value={stat.c} />
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
