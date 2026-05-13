'use client'
import { useState } from 'react'
import { User, Users, Plug, CreditCard, Save, Link2, Unlink, Mail, Calendar } from 'lucide-react'

const tabs = [
  { id: 'profile', label: 'Profile', icon: User },
  { id: 'team', label: 'Team', icon: Users },
  { id: 'integrations', label: 'Integrations', icon: Plug },
  { id: 'billing', label: 'Billing', icon: CreditCard },
]

const teamMembers = [
  { id: 1, name: 'Alex Morgan', email: 'alex@speedagency.io', role: 'Admin', avatar: 'AM', color: '#A855F7' },
  { id: 2, name: 'Jordan Kim', email: 'jordan@speedagency.io', role: 'Member', avatar: 'JK', color: '#22D3EE' },
  { id: 3, name: 'Sam Taylor', email: 'sam@speedagency.io', role: 'Member', avatar: 'ST', color: '#10B981' },
]

const integrations = [
  { id: 'gmail', name: 'Gmail', desc: 'Email sending and inbox management', connected: true, color: '#EA4335' },
  { id: 'calendar', name: 'Google Calendar', desc: 'Meeting scheduling and calendar sync', connected: true, color: '#4285F4' },
  { id: 'linkedin', name: 'LinkedIn', desc: 'LinkedIn outreach and automation', connected: true, color: '#0A66C2' },
  { id: 'apollo', name: 'Apollo.io', desc: 'Contact and company enrichment', connected: true, color: '#22D3EE' },
  { id: 'supabase', name: 'Supabase', desc: 'Database and authentication', connected: true, color: '#3ECF8E' },
  { id: 'hunter', name: 'Hunter.io', desc: 'Email discovery and verification', connected: false, color: '#F59E0B' },
]

const roleColors: Record<string, string> = { Admin: '#A855F7', Member: '#666' }

export default function SettingsPage() {
  const [activeTab, setActiveTab] = useState('profile')
  const [profile, setProfile] = useState({ name: 'Alex Morgan', email: 'alex@speedagency.io', title: 'Head of Sales', phone: '+1 415 555 0192', timezone: 'America/Los_Angeles', bio: 'Building the Speed Agency outbound machine. 8+ years in B2B SaaS sales.' })

  return (
    <div>
      <div className="page-header">
        <div><h1 className="page-title">Settings</h1><p className="page-subtitle">Manage your account and workspace</p></div>
      </div>
      <div className="flex gap-6">
        <div className="w-48 shrink-0 space-y-1">
          {tabs.map(tab => (
            <button key={tab.id} onClick={() => setActiveTab(tab.id)} className="w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition-all duration-150 text-left" style={{ background: activeTab === tab.id ? 'rgba(168,85,247,0.12)' : 'transparent', color: activeTab === tab.id ? '#C084FC' : 'rgba(255,255,255,0.5)' }}>
              <tab.icon className="w-4 h-4" />{tab.label}
            </button>
          ))}
        </div>
        <div className="flex-1 max-w-2xl">
          {activeTab === 'profile' && (
            <div className="card p-6">
              <p className="section-title mb-5">Profile Settings</p>
              <div className="flex items-center gap-4 mb-6 pb-6 border-b border-border-subtle">
                <div className="w-16 h-16 rounded-full flex items-center justify-center text-xl font-bold text-white" style={{ background: 'linear-gradient(135deg, #A855F7, #9333EA)' }}>AM</div>
                <div><button className="btn-ghost text-xs mb-1">Change avatar</button><p className="text-xs text-white/30">JPG, PNG or GIF. Max 2MB.</p></div>
              </div>
              <div className="space-y-4">
                <div className="grid grid-cols-2 gap-4">
                  <div><label className="text-xs text-white/40 mb-1.5 block">Full Name</label><input className="input-field" value={profile.name} onChange={e => setProfile(p => ({ ...p, name: e.target.value }))} /></div>
                  <div><label className="text-xs text-white/40 mb-1.5 block">Job Title</label><input className="input-field" value={profile.title} onChange={e => setProfile(p => ({ ...p, title: e.target.value }))} /></div>
                </div>
                <div><label className="text-xs text-white/40 mb-1.5 block">Email</label><input className="input-field" type="email" value={profile.email} readOnly /></div>
                <div><label className="text-xs text-white/40 mb-1.5 block">Phone</label><input className="input-field" value={profile.phone} onChange={e => setProfile(p => ({ ...p, phone: e.target.value }))} /></div>
                <div><label className="text-xs text-white/40 mb-1.5 block">Timezone</label><select className="input-field" value={profile.timezone} onChange={e => setProfile(p => ({ ...p, timezone: e.target.value }))}><option value="America/Los_Angeles">Pacific Time (PT)</option><option value="America/New_York">Eastern Time (ET)</option><option value="Europe/London">London (GMT)</option></select></div>
                <div><label className="text-xs text-white/40 mb-1.5 block">Bio / Notes</label><textarea className="input-field resize-none" rows={3} value={profile.bio} onChange={e => setProfile(p => ({ ...p, bio: e.target.value }))} /></div>
                <div className="pt-2"><button className="btn-primary flex items-center gap-2"><Save className="w-4 h-4" />Save Changes</button></div>
              </div>
            </div>
          )}
          {activeTab === 'team' && (
            <div className="card p-6">
              <div className="flex items-center justify-between mb-5"><p className="section-title mb-0">Team Members</p><button className="btn-primary text-sm flex items-center gap-2"><Users className="w-4 h-4" />Invite Member</button></div>
              <div className="space-y-3">
                {teamMembers.map(member => (
                  <div key={member.id} className="flex items-center justify-between p-4 rounded-xl" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.05)' }}>
                    <div className="flex items-center gap-3">
                      <div className="w-9 h-9 rounded-full flex items-center justify-center text-xs font-bold text-white" style={{ background: member.color }}>{member.avatar}</div>
                      <div><p className="text-sm font-semibold">{member.name}</p><p className="text-xs text-white/40">{member.email}</p></div>
                    </div>
                    <span className="badge text-xs" style={{ background: `${roleColors[member.role]}22`, color: roleColors[member.role] }}>{member.role}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
          {activeTab === 'integrations' && (
            <div className="space-y-4">
              <p className="section-title">Connected Integrations</p>
              {integrations.map(int => (
                <div key={int.id} className="card p-4 flex items-center justify-between">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: `${int.color}18` }}><Plug className="w-5 h-5" style={{ color: int.color }} /></div>
                    <div><p className="font-semibold text-sm">{int.name}</p><p className="text-xs text-white/30">{int.desc}</p></div>
                  </div>
                  <button className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all duration-150 ${int.connected ? 'border border-white/10 text-white/60 hover:border-red-500/30 hover:text-red-400' : 'btn-primary'}`}>
                    {int.connected ? <><Unlink className="w-4 h-4" />Disconnect</> : <><Link2 className="w-4 h-4" />Connect</>}
                  </button>
                </div>
              ))}
            </div>
          )}
          {activeTab === 'billing' && (
            <div className="card p-6">
              <p className="section-title mb-5">Current Plan</p>
              <div className="p-5 rounded-xl mb-5" style={{ background: 'linear-gradient(135deg, rgba(168,85,247,0.15), rgba(147,51,234,0.08))', border: '1px solid rgba(168,85,247,0.2)' }}>
                <div className="flex items-center justify-between mb-3"><span className="text-lg font-bold text-white">Pro Plan</span><span className="badge-purple">Active</span></div>
                <p className="text-3xl font-bold mb-1">£149<span className="text-sm text-white/40 font-normal">/month</span></p>
                <p className="text-xs text-white/40">Unlimited contacts, sequences, and integrations</p>
              </div>
              <div className="grid grid-cols-3 gap-4 mb-6">
                {[{ l: 'Contacts', v: '2,847 / ∞' }, { l: 'Sequences', v: '12 / ∞' }, { l: 'Team Members', v: '3 / 5' }].map(s => (
                  <div key={s.l} className="p-3 rounded-lg text-center" style={{ background: 'rgba(255,255,255,0.03)' }}><p className="text-xs text-white/40 mb-1">{s.l}</p><p className="text-sm font-semibold">{s.v}</p></div>
                ))}
              </div>
              <button className="btn-ghost w-full">Manage Subscription</button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
