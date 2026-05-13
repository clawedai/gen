'use client'
import { useState } from 'react'
import {
  Plus, Zap, Search, RefreshCw, CheckCircle, XCircle, AlertCircle,
  ArrowRight, Linkedin, Mail, Globe, Target, Clock
} from 'lucide-react'

// --- Config ---
const platforms = [
  { id: 'instagram', label: 'Instagram', icon: '📸', color: '#E1306C', desc: 'DESP signals, competitor monitoring' },
  { id: 'linkedin', label: 'LinkedIn', icon: '💼', color: '#0A66C2', desc: 'INT signals, decision maker mapping' },
  { id: 'apollo', label: 'Apollo.io', icon: '🪐', color: '#22D3EE', desc: 'Company & contact enrichment' },
  { id: 'zoominfo', label: 'ZoomInfo', icon: '🔍', color: '#10B981', desc: 'Firmographic data, technographics' },
  { id: 'crunchbase', label: 'Crunchbase', icon: '💰', color: '#F59E0B', desc: 'Funding, hiring signals' },
  { id: 'hunter', label: 'Hunter.io', icon: '🎯', color: '#A855F7', desc: 'Email discovery & verification' },
]

const icpTypes = [
  { id: 'h1', label: 'H1 — Tier 1', color: '#A855F7', desc: 'Highest priority, fastest close' },
  { id: 'h2', label: 'H2 — Tier 2', color: '#22D3EE', desc: 'Mid priority, standard cycle' },
  { id: 'h3', label: 'H3 — Tier 3', color: '#3B82F6', desc: 'Lower priority, longer nurture' },
]

const profileTypes = [
  { id: 'competitor', label: 'Competitor', color: '#EF4444', icon: '⚔️', desc: 'Monitor competitors, track signals' },
  { id: 'client', label: 'Client', color: '#10B981', icon: '🤝', desc: 'Track prospects and opportunities' },
  { id: 'both', label: 'Both', color: '#F59E0B', icon: '🎯', desc: 'Both monitoring and outreach' },
]

const factors = [
  { id: 'desp', label: 'DESP Score', weight: 0.85, desc: 'Desperation/Intent signals from behavioral data' },
  { id: 'icp_match', label: 'ICP Match', weight: 0.80, desc: 'Title, company size, industry alignment' },
  { id: 'engagement', label: 'Engagement Rate', weight: 0.65, desc: 'Recent activity and content engagement' },
  { id: 'signal_freshness', label: 'Signal Freshness', weight: 0.70, desc: 'Recency of last detected signal (half-life: 48h)' },
  { id: 'firm_size', label: 'Company Size', weight: 0.50, desc: 'Employee count and growth trajectory' },
  { id: 'funding', label: 'Funding Signals', weight: 0.55, desc: 'Recent rounds, hiring surges' },
]

interface Job {
  id: string
  name: string
  platform: string
  status: 'running' | 'done' | 'error'
  progress: number
  profiles: number
  added: string
}

// --- Status Config ---
const statusConfig: Record<string, { color: string; label: string; icon: React.ReactNode }> = {
  running: { color: '#A855F7', label: 'Running', icon: <RefreshCw className="w-3.5 h-3.5 animate-spin" /> },
  done:    { color: '#10B981', label: 'Done',    icon: <CheckCircle className="w-3.5 h-3.5" /> },
  error:   { color: '#EF4444', label: 'Error',   icon: <XCircle className="w-3.5 h-3.5" /> },
}

// --- Notification Toast ---
function Toast({ message, onDone }: { message: string; onDone: () => void }) {
  useState(() => { const t = setTimeout(onDone, 2500); return () => clearTimeout(t) })
  return (
    <div
      className="fixed bottom-6 right-6 z-50 px-4 py-3 rounded-xl text-sm font-medium shadow-xl"
      style={{ background: '#1A1A24', border: '1px solid rgba(168,85,247,0.4)', color: '#A855F7' }}
    >
      {message}
    </div>
  )
}

// --- Page ---
export default function IntegrationPage() {
  const [showWizard, setShowWizard] = useState(false)
  const [profileId, setProfileId] = useState('')
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([])
  const [selectedICP, setSelectedICP] = useState('')
  const [selectedProfileType, setSelectedProfileType] = useState('')
  const [factorWeights, setFactorWeights] = useState(() =>
    Object.fromEntries(factors.map(f => [f.id, f.weight]))
  )
  const [jobs, setJobs] = useState<Job[]>([
    { id: '1', name: 'Apollo → Apollo profile sync', platform: 'apollo', status: 'running', progress: 68, profiles: 142, added: '2h ago' },
    { id: '2', name: 'LinkedIn VP eng scraping', platform: 'linkedin', status: 'done', progress: 100, profiles: 89, added: '1d ago' },
    { id: '3', name: 'Instagram competitor monitoring', platform: 'instagram', status: 'done', progress: 100, profiles: 24, added: '2d ago' },
    { id: '4', name: 'Hunter email enrichment', platform: 'hunter', status: 'done', progress: 100, profiles: 67, added: '3d ago' },
  ])
  const [toast, setToast] = useState<string | null>(null)

  const togglePlatform = (id: string) => {
    setSelectedPlatforms(prev =>
      prev.includes(id) ? prev.filter(p => p !== id) : [...prev, id]
    )
  }

  const openWizard = (platformId?: string) => {
    setShowWizard(true)
    setProfileId('')
    setSelectedPlatforms(platformId ? [platformId] : [])
    setSelectedICP('')
    setSelectedProfileType('')
    setFactorWeights(Object.fromEntries(factors.map(f => [f.id, f.weight])))
  }

  const handleStart = () => {
    const platformLabels = selectedPlatforms.map(id => platforms.find(p => p.id === id)?.label || id).join(', ')
    const icpLabel = icpTypes.find(i => i.id === selectedICP)?.label || selectedICP
    const profileLabel = profileTypes.find(p => p.id === selectedProfileType)?.label || selectedProfileType

    const newJob: Job = {
      id: Date.now().toString(),
      name: `${platformLabels} — ${profileLabel}${icpLabel ? ` (${icpLabel})` : ''}`,
      platform: selectedPlatforms[0] || 'instagram',
      status: 'running',
      progress: 0,
      profiles: 0,
      added: 'Just now',
    }

    setJobs(prev => [newJob, ...prev])
    setShowWizard(false)
    setToast(`${newJob.name} started`)

    // Simulate progress
    let progress = 0
    const interval = setInterval(() => {
      progress += Math.floor(Math.random() * 15) + 5
      if (progress >= 100) {
        progress = 100
        clearInterval(interval)
        setJobs(prev => prev.map(j => j.id === newJob.id ? { ...j, progress: 100, status: 'done', profiles: Math.floor(Math.random() * 50) + 10 } : j))
      } else {
        setJobs(prev => prev.map(j => j.id === newJob.id ? { ...j, progress } : j))
      }
    }, 1500)
  }

  const handleDeleteJob = (id: string) => {
    setJobs(prev => prev.filter(j => j.id !== id))
    setToast('Job deleted')
  }

  return (
    <div>
      {toast && <Toast message={toast} onDone={() => setToast(null)} />}

      {!showWizard ? (
        <>
          <div className="page-header">
            <div>
              <h1 className="page-title">Integration Hub</h1>
              <p className="page-subtitle">Connect platforms, import profiles, and run intelligent integration pipelines</p>
            </div>
            <button className="btn-primary flex items-center gap-2" onClick={() => openWizard()}>
              <Plus className="w-4 h-4" />
              New Integration
            </button>
          </div>

          {/* Platform Cards */}
          <div className="mb-8">
            <p className="section-title">Connected Platforms</p>
            <div className="grid grid-cols-3 gap-3">
              {platforms.map((p) => (
                <div
                  key={p.id}
                  onClick={() => openWizard(p.id)}
                  className="card p-4 flex items-center gap-4 cursor-pointer transition-all duration-150 hover:bg-white/[0.03]"
                  style={{ borderColor: 'rgba(255,255,255,0.06)' }}
                >
                  <div
                    className="w-10 h-10 rounded-lg flex items-center justify-center text-lg"
                    style={{ background: `${p.color}18` }}
                  >
                    {p.icon}
                  </div>
                  <div>
                    <p className="font-semibold text-sm">{p.label}</p>
                    <p className="text-xs text-white/30">{p.desc}</p>
                  </div>
                  <div className="ml-auto">
                    <div className="w-2 h-2 rounded-full" style={{ background: '#10B981' }} />
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Jobs Table */}
          <div className="card">
            <div className="p-5 border-b border-border-subtle">
              <p className="section-title">Recent Integration Jobs</p>
            </div>
            <table className="w-full">
              <thead>
                <tr className="border-b border-border-subtle">
                  <th className="table-header table-cell text-left">Job</th>
                  <th className="table-header table-cell text-left">Platform</th>
                  <th className="table-header table-cell text-left">Status</th>
                  <th className="table-header table-cell text-left">Progress</th>
                  <th className="table-header table-cell text-right">Profiles</th>
                  <th className="table-header table-cell text-right">Added</th>
                  <th className="table-header table-cell text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {jobs.map((job) => {
                  const cfg = statusConfig[job.status]
                  const platform = platforms.find(p => p.id === job.platform)
                  return (
                    <tr key={job.id} className="table-row group">
                      <td className="table-cell font-medium">{job.name}</td>
                      <td className="table-cell">
                        <span className="flex items-center gap-1.5 text-xs text-white/50">
                          <span>{platform?.icon}</span>
                          {platform?.label}
                        </span>
                      </td>
                      <td className="table-cell">
                        <span className="flex items-center gap-1.5 text-xs" style={{ color: cfg.color }}>
                          {cfg.icon}
                          {cfg.label}
                        </span>
                      </td>
                      <td className="table-cell">
                        <div className="flex items-center gap-2">
                          <div className="w-24 h-1.5 rounded-full" style={{ background: 'rgba(255,255,255,0.08)' }}>
                            <div
                              className="h-full rounded-full transition-all duration-500"
                              style={{ width: `${job.progress}%`, background: cfg.color }}
                            />
                          </div>
                          <span className="text-xs text-white/40">{job.progress}%</span>
                        </div>
                      </td>
                      <td className="table-cell text-right font-medium">{job.status === 'running' ? '—' : job.profiles}</td>
                      <td className="table-cell text-right text-white/40 text-xs">{job.added}</td>
                      <td className="table-cell text-right">
                        {job.status === 'done' || job.status === 'error' ? (
                          <button
                            onClick={() => handleDeleteJob(job.id)}
                            className="btn-icon p-1.5 opacity-0 group-hover:opacity-100 transition-opacity"
                            title="Delete job"
                          >
                            <XCircle className="w-3.5 h-3.5 text-red-400" />
                          </button>
                        ) : (
                          <span className="flex items-center gap-1 text-xs text-white/20">
                            <Clock className="w-3 h-3" />
                          </span>
                        )}
                      </td>
                    </tr>
                  )
                })}
                {jobs.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-16 text-center text-white/30 text-sm">
                      No jobs yet — click a platform card or "New Integration" to start
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>

          {/* Factor Weights */}
          <div className="mt-6">
            <p className="section-title">Integration Factor Weights</p>
            <div className="grid grid-cols-2 gap-3">
              {factors.map((factor) => (
                <div key={factor.id} className="card p-4">
                  <div className="flex items-center justify-between mb-2">
                    <div>
                      <p className="text-sm font-semibold">{factor.label}</p>
                      <p className="text-xs text-white/30 mt-0.5">{factor.desc}</p>
                    </div>
                    <span className="badge-purple text-xs">{(factorWeights[factor.id] * 100).toFixed(0)}%</span>
                  </div>
                  <input
                    type="range" min="0" max="100"
                    value={factorWeights[factor.id] * 100}
                    onChange={(e) => setFactorWeights(prev => ({ ...prev, [factor.id]: parseInt(e.target.value) / 100 }))}
                    className="w-full accent-[#A855F7]"
                  />
                </div>
              ))}
            </div>
          </div>
        </>
      ) : (
        /* Integration Wizard */
        <div className="max-w-3xl mx-auto">
          <div className="flex items-center justify-between mb-8">
            <div>
              <h1 className="page-title">New Integration</h1>
              <p className="page-subtitle">Configure your integration pipeline step by step</p>
            </div>
            <button className="btn-ghost text-sm" onClick={() => setShowWizard(false)}>
              ← Back to Hub
            </button>
          </div>

          {/* Step 1: Profile ID */}
          <div className="card p-6 mb-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold" style={{ background: '#A855F7' }}>1</div>
              <p className="font-semibold">Profile ID</p>
            </div>
            <div className="relative">
              <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
              <input
                className="input-field pl-10"
                placeholder="Enter profile URL, username, or ID..."
                value={profileId}
                onChange={(e) => setProfileId(e.target.value)}
              />
            </div>
            <p className="text-xs text-white/30 mt-2">e.g. instagram.com/username, linkedin.com/in/person, Apollo contact ID</p>
          </div>

          {/* Step 2: Platform */}
          <div className="card p-6 mb-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold" style={{ background: '#A855F7' }}>2</div>
              <p className="font-semibold">Select Platform</p>
            </div>
            <div className="grid grid-cols-3 gap-2">
              {platforms.map((p) => (
                <button
                  key={p.id}
                  onClick={() => togglePlatform(p.id)}
                  className="p-3 rounded-lg border text-left transition-all duration-150"
                  style={{
                    borderColor: selectedPlatforms.includes(p.id) ? p.color : 'rgba(255,255,255,0.06)',
                    background: selectedPlatforms.includes(p.id) ? `${p.color}12` : 'transparent',
                  }}
                >
                  <p className="text-lg mb-1">{p.icon}</p>
                  <p className="text-xs font-semibold">{p.label}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Step 3: ICP Type */}
          <div className="card p-6 mb-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold" style={{ background: '#A855F7' }}>3</div>
              <p className="font-semibold">ICP Tier</p>
            </div>
            <div className="grid grid-cols-3 gap-3">
              {icpTypes.map((icp) => (
                <button
                  key={icp.id}
                  onClick={() => setSelectedICP(icp.id)}
                  className="p-4 rounded-lg border text-center transition-all duration-150"
                  style={{
                    borderColor: selectedICP === icp.id ? icp.color : 'rgba(255,255,255,0.06)',
                    background: selectedICP === icp.id ? `${icp.color}12` : 'transparent',
                  }}
                >
                  <p className="text-xs font-bold mb-1" style={{ color: icp.color }}>{icp.label}</p>
                  <p className="text-xs text-white/30">{icp.desc}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Step 4: Profile Type */}
          <div className="card p-6 mb-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold" style={{ background: '#A855F7' }}>4</div>
              <p className="font-semibold">Profile Type</p>
            </div>
            <div className="grid grid-cols-3 gap-3">
              {profileTypes.map((pt) => (
                <button
                  key={pt.id}
                  onClick={() => setSelectedProfileType(pt.id)}
                  className="p-4 rounded-lg border text-center transition-all duration-150"
                  style={{
                    borderColor: selectedProfileType === pt.id ? pt.color : 'rgba(255,255,255,0.06)',
                    background: selectedProfileType === pt.id ? `${pt.color}12` : 'transparent',
                  }}
                >
                  <p className="text-2xl mb-2">{pt.icon}</p>
                  <p className="text-sm font-bold" style={{ color: pt.color }}>{pt.label}</p>
                  <p className="text-xs text-white/30 mt-1">{pt.desc}</p>
                </button>
              ))}
            </div>
          </div>

          {/* Step 5: Factor Weights */}
          <div className="card p-6 mb-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-7 h-7 rounded-full flex items-center justify-center text-xs font-bold" style={{ background: '#A855F7' }}>5</div>
              <p className="font-semibold">Integration Factor Weights</p>
            </div>
            <p className="text-xs text-white/30 mb-4">Adjust how each factor influences the integration score and routing decision.</p>
            <div className="space-y-4">
              {factors.map((factor) => (
                <div key={factor.id}>
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm">{factor.label}</span>
                    <span className="badge-purple text-xs">{(factorWeights[factor.id] * 100).toFixed(0)}%</span>
                  </div>
                  <input
                    type="range" min="0" max="100"
                    value={factorWeights[factor.id] * 100}
                    onChange={(e) => setFactorWeights(prev => ({ ...prev, [factor.id]: parseInt(e.target.value) / 100 }))}
                    className="w-full accent-[#A855F7]"
                  />
                </div>
              ))}
            </div>
          </div>

          {/* CTA */}
          <div className="card p-6" style={{ borderColor: 'rgba(168,85,247,0.2)' }}>
            <div className="flex items-center justify-between">
              <div>
                <p className="font-semibold text-sm mb-1">Ready to integrate</p>
                <p className="text-xs text-white/40">
                  {selectedPlatforms.length > 0 ? selectedPlatforms.map(id => platforms.find(p => p.id === id)?.label).join(', ') : 'No platform selected'}
                  {selectedICP ? ` · ${icpTypes.find(i => i.id === selectedICP)?.label}` : ' · No ICP selected'}
                  {selectedProfileType ? ` · ${profileTypes.find(p => p.id === selectedProfileType)?.label}` : ' · No type selected'}
                </p>
              </div>
              <button
                onClick={handleStart}
                disabled={selectedPlatforms.length === 0}
                className="btn-primary flex items-center gap-2 disabled:opacity-40"
              >
                <Zap className="w-4 h-4" />
                Start Integration
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
