'use client'
import { useState, useEffect, useCallback } from 'react'
import {
  Search, RefreshCw, Globe, Linkedin, Instagram, Twitter, Phone, Mail,
  ChevronDown, CheckSquare, Square, Zap, ArrowRight, Loader2,
  User, Building, MapPin, Users, Briefcase,
} from 'lucide-react'
import { createClient } from '@supabase/supabase-js'
import ComposerModal from '@/components/email/ComposerModal'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

// ── Types ──────────────────────────────────────────────────────────────────────

interface Prospect {
  id: string
  company_name: string | null
  contact_name: string | null
  contact_email: string | null
  domain: string | null
  phone: string | null
  job_title: string | null
  scrape_source: string | null
  lead_id: string | null
  icp_status: string | null
  raw_data: Record<string, unknown>
  source_username: string | null
  linkedin_url: string | null
  instagram_handle: string | null
  twitter_handle: string | null
  industry: string | null
  country: string | null
  company_size: string | null
  seniority_level: string | null
  created_at: string
  // denormalized from raw_data
  instagram_username: string | null
  linkedin_username: string | null
  twitter_username: string | null
  bio: string | null
  follower_count: number | null
}

type EnrichState = 'idle' | 'loading' | 'success' | 'error'
type EvaluateState = 'idle' | 'loading' | 'passed' | 'rejected'

// ── Avatar ─────────────────────────────────────────────────────────────────────

const AVATAR_COLORS = ['#A855F7', '#22D3EE', '#10B981', '#F59E0B', '#3B82F6', '#EF4444', '#EC4899', '#8B5CF6']

function initials(name: string | null) {
  if (!name) return '?'
  return name.split(' ').map(w => w[0]).join('').toUpperCase().slice(0, 2)
}

// ── ICP status badge ────────────────────────────────────────────────────────────

function IcpBadge({ status }: { status: string | null }) {
  const map: Record<string, { bg: string; color: string; label: string }> = {
    pending:    { bg: 'rgba(245,158,11,0.15)', color: '#F59E0B', label: 'Pending' },
    passed:     { bg: 'rgba(16,185,129,0.15)', color: '#10B981', label: 'ICP Pass' },
    rejected:   { bg: 'rgba(239,68,68,0.15)',  color: '#EF4444', label: 'Rejected' },
    manual_override: { bg: 'rgba(168,85,247,0.15)', color: '#A855F7', label: 'Override' },
  }
  const c = map[status || 'pending'] || map.pending
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold"
      style={{ background: c.bg, color: c.color }}
    >
      {c.label}
    </span>
  )
}

// ── Enrichment indicator ─────────────────────────────────────────────────────────

function EnrichBadge({ fields }: { fields: string[] }) {
  if (!fields.length) return null
  return (
    <div className="flex items-center gap-1">
      <span
        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold"
        style={{ background: 'rgba(59,130,246,0.15)', color: '#60A5FA' }}
      >
        <Zap className="w-3 h-3" />
        Enriched
      </span>
      <span className="text-[10px] text-white/25">{fields.length} fields</span>
    </div>
  )
}

// ── Social link helper ─────────────────────────────────────────────────────────

function SocialLink({ href, icon, color, label }: {
  href: string | null
  icon: React.ReactNode
  color: string
  label: string
}) {
  if (!href) return <span className="text-white/15">—</span>
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      title={label}
      className="inline-flex items-center justify-center w-6 h-6 rounded hover:bg-white/5 transition-colors"
    >
      {icon}
    </a>
  )
}

// ── Prospect Row ────────────────────────────────────────────────────────────────

function ProspectRow({
  prospect,
  selected,
  onToggle,
  onEnrich,
  onEvaluate,
  enrichState,
  evaluateState,
  avatarColor,
}: {
  prospect: Prospect
  selected: boolean
  onToggle: (id: string) => void
  onEnrich: (id: string) => void
  onEvaluate: (id: string) => void
  enrichState: EnrichState
  evaluateState: EvaluateState
  avatarColor: string
}) {
  const name = prospect.contact_name || prospect.source_username || prospect.instagram_username || 'Unknown'
  const email = prospect.contact_email || null
  const company = prospect.company_name || null
  const domain = prospect.domain || null

  // Extract from raw_data for display
  const rd = prospect.raw_data || {}
  const igHandle = prospect.instagram_handle || prospect.instagram_username || rd['instagram_username'] as string | null
  const liHandle = prospect.linkedin_url || rd['linkedin_url'] as string | null
  const twHandle = prospect.twitter_handle || prospect.twitter_username || rd['twitter_username'] as string | null
  const bio = prospect.bio || rd['bio'] as string | null
  const jobTitle = prospect.job_title || rd['job_title'] as string | null
  const industry = prospect.industry || rd['industry'] as string | null
  const country = prospect.country || rd['country'] as string | null
  const seniority = prospect.seniority_level || rd['seniority_level'] as string | null
  const companySize = prospect.company_size || rd['company_size'] as string | null
  const followers = prospect.follower_count || rd['follower_count'] as number | null

  const igHref = igHandle ? `https://instagram.com/${igHandle.replace('@', '')}` : null
  const liHref = liHandle && !liHandle.startsWith('http') ? `https://linkedin.com/in/${liHandle}` : liHandle
  const twHref = twHandle ? `https://twitter.com/${twHandle.replace('@', '')}` : null

  const isEnriching = enrichState === 'loading'
  const isEvaluating = evaluateState === 'loading'
  const icpPassed = evaluateState === 'passed'

  const enrichedFields = [
    industry && 'industry',
    country && 'country',
    seniority && 'seniority',
    companySize && 'size',
    bio && 'bio',
  ].filter(Boolean) as string[]

  return (
    <tr className="border-b border-white/5 hover:bg-white/[0.02] transition-colors group">
      {/* Checkbox */}
      <td className="table-cell w-10 pr-0">
        <button
          onClick={() => onToggle(prospect.id)}
          className="flex items-center justify-center w-5 h-5 transition-colors"
        >
          {selected
            ? <CheckSquare className="w-4 h-4" style={{ color: '#A855F7' }} />
            : <Square className="w-4 h-4 text-white/20" />}
        </button>
      </td>

      {/* Contact */}
      <td className="table-cell">
        <div className="flex items-center gap-3">
          <div
            className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
            style={{ background: avatarColor }}
          >
            {initials(name)}
          </div>
          <div className="min-w-0">
            <div className="flex items-center gap-2">
              <p className="font-medium text-sm text-white truncate">{name}</p>
              <IcpBadge status={prospect.icp_status} />
            </div>
            {jobTitle && <p className="text-xs text-white/30 truncate">{jobTitle}</p>}
            {bio && <p className="text-xs text-white/20 truncate max-w-[200px]">{bio}</p>}
          </div>
        </div>
      </td>

      {/* Company */}
      <td className="table-cell">
        {company ? (
          <div className="flex items-center gap-1.5">
            <Building className="w-3 h-3 text-white/30 shrink-0" />
            <span className="text-sm text-white/60 truncate">{company}</span>
          </div>
        ) : (
          <span className="text-white/15">—</span>
        )}
      </td>

      {/* Industry */}
      <td className="table-cell">
        {industry ? (
          <span className="text-xs px-2 py-0.5 rounded-full text-white/50 truncate" style={{ background: 'rgba(255,255,255,0.05)' }}>
            {industry}
          </span>
        ) : (
          <span className="text-white/15">—</span>
        )}
      </td>

      {/* Country */}
      <td className="table-cell">
        {country ? (
          <div className="flex items-center gap-1">
            <MapPin className="w-3 h-3 text-white/30 shrink-0" />
            <span className="text-xs text-white/50">{country}</span>
          </div>
        ) : (
          <span className="text-white/15">—</span>
        )}
      </td>

      {/* Seniority */}
      <td className="table-cell">
        {seniority ? (
          <span className="text-xs text-white/50">{seniority}</span>
        ) : (
          <span className="text-white/15">—</span>
        )}
      </td>

      {/* Size */}
      <td className="table-cell">
        {companySize ? (
          <span className="text-xs text-white/50">{companySize}</span>
        ) : followers != null ? (
          <span className="text-xs text-white/30">{followers.toLocaleString()} followers</span>
        ) : (
          <span className="text-white/15">—</span>
        )}
      </td>

      {/* Website */}
      <td className="table-cell">
        <SocialLink
          href={domain ? `https://${domain}` : null}
          icon={<Globe className="w-3.5 h-3.5 text-white/40" />}
          color="#fff"
          label={domain || ''}
        />
      </td>

      {/* LinkedIn */}
      <td className="table-cell text-center">
        <SocialLink
          href={liHref || null}
          icon={<Linkedin className="w-3.5 h-3.5" style={{ color: '#0A66C2' }} />}
          color="#0A66C2"
          label="LinkedIn"
        />
      </td>

      {/* Instagram */}
      <td className="table-cell text-center">
        <SocialLink
          href={igHref || null}
          icon={<Instagram className="w-3.5 h-3.5" style={{ color: '#E1306C' }} />}
          color="#E1306C"
          label="Instagram"
        />
      </td>

      {/* Twitter */}
      <td className="table-cell text-center">
        <SocialLink
          href={twHref || null}
          icon={<Twitter className="w-3.5 h-3.5 text-white/40" />}
          color="#fff"
          label="Twitter"
        />
      </td>

      {/* Email */}
      <td className="table-cell">
        <SocialLink
          href={email ? `mailto:${email}` : null}
          icon={<Mail className="w-3.5 h-3.5 text-white/40" />}
          color="#fff"
          label={email || ''}
        />
      </td>

      {/* Actions */}
      <td className="table-cell">
        <div className="flex items-center gap-1.5">
          {/* Enrich button */}
          <button
            onClick={() => onEnrich(prospect.id)}
            disabled={isEnriching || isEvaluating}
            title="Enrich profile"
            className="flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium transition-all disabled:opacity-40 hover:opacity-80"
            style={{
              background: isEnriching ? 'rgba(59,130,246,0.2)' : 'rgba(59,130,246,0.1)',
              color: '#60A5FA',
              border: '1px solid rgba(59,130,246,0.2)',
            }}
          >
            {isEnriching
              ? <Loader2 className="w-3 h-3 animate-spin" />
              : <Zap className="w-3 h-3" />}
            Enrich
          </button>

          {/* Evaluate / Move to Leads */}
          {icpPassed || prospect.icp_status === 'passed' ? (
            <div className="flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium"
              style={{ background: 'rgba(16,185,129,0.1)', color: '#10B981', border: '1px solid rgba(16,185,129,0.2)' }}>
              <CheckSquare className="w-3 h-3" />
              ICP Pass
            </div>
          ) : prospect.icp_status === 'rejected' ? (
            <span className="text-[11px] px-2 py-1 rounded-lg text-red-400/60" style={{ background: 'rgba(239,68,68,0.08)' }}>
              Rejected
            </span>
          ) : (
            <button
              onClick={() => onEvaluate(prospect.id)}
              disabled={isEnriching || isEvaluating}
              title="Run ICP check and move to leads"
              className="flex items-center gap-1 px-2 py-1 rounded-lg text-[11px] font-medium transition-all disabled:opacity-40 hover:opacity-80"
              style={{
                background: 'rgba(16,185,129,0.1)',
                color: '#10B981',
                border: '1px solid rgba(16,185,129,0.2)',
              }}
            >
              {isEvaluating
                ? <Loader2 className="w-3 h-3 animate-spin" />
                : <ArrowRight className="w-3 h-3" />}
              ICP Check
            </button>
          )}
        </div>
      </td>
    </tr>
  )
}

// ── Page ───────────────────────────────────────────────────────────────────────
export default function ContactsPage() {
  const [prospects, setProspects] = useState<Prospect[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)

  // Selection
  const [selectedIds, setSelectedIds] = useState<Set<string>>(new Set())

  // Per-row states: id -> EnrichState | EvaluateState
  const [enrichStates, setEnrichStates] = useState<Record<string, EnrichState>>({})
  const [evaluateStates, setEvaluateStates] = useState<Record<string, EvaluateState>>({})

  // Toast
  const [toast, setToast] = useState<{ msg: string; type: 'success' | 'error' | 'info' } | null>(null)

  // Bulk actions
  const [bulkEnriching, setBulkEnriching] = useState(false)

  const showToast = (msg: string, type: 'success' | 'error' | 'info' = 'success') => {
    setToast({ msg, type })
    setTimeout(() => setToast(null), 3500)
  }

  const fetchProspects = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const { data, error: sbErr } = await supabase
        .from('quantrix_prospects')
        .select('*')
        .order('updated_at', { ascending: false })
        .limit(200)
      if (sbErr) throw new Error(sbErr.message)

      const merged: Prospect[] = (data || []).map((p) => {
        const rd = (p.raw_data || {}) as Record<string, unknown>
        return {
          ...p,
          instagram_username: p.instagram_username ?? rd['instagram_username'] ?? null,
          linkedin_username: p.linkedin_username ?? rd['linkedin_username'] ?? null,
          twitter_username: p.twitter_username ?? rd['twitter_username'] ?? null,
          bio: p.bio ?? rd['bio'] ?? null,
          follower_count: p.follower_count ?? rd['follower_count'] ?? null,
          industry: p.industry ?? rd['industry'] ?? null,
          country: p.country ?? rd['country'] ?? null,
          company_size: p.company_size ?? rd['company_size'] ?? null,
          seniority_level: p.seniority_level ?? rd['seniority_level'] ?? null,
        } as Prospect
      })
      setProspects(merged)
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchProspects() }, [fetchProspects])

  // ── Selection ────────────────────────────────────────────────────────────────

  const toggleSelect = (id: string) => {
    setSelectedIds(prev => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const selectAll = () => {
    if (selectedIds.size === prospects.length) {
      setSelectedIds(new Set())
    } else {
      setSelectedIds(new Set(prospects.map(p => p.id)))
    }
  }

  const selectedCount = selectedIds.size

  // ── Enrich ──────────────────────────────────────────────────────────────────
  // ── Enrich ──────────────────────────────────────────────────────────────────
const enrichProspect = async (id: string) => {
    setEnrichStates(prev => ({ ...prev, [id]: 'error' }))
    showToast('Enrichment runs from the vquil scraper tab.', 'error')
    setTimeout(() => setEnrichStates(prev => ({ ...prev, [id]: 'idle' })), 3000)
  }

  const enrichAllSelected = async () => {
    showToast('Use the vquil scraper tab to bulk-enrich contacts.', 'error')
  }

  const evaluateProspect = async (id: string) => {
    showToast('ICP evaluation runs from the vquil scraper tab after enrichment.', 'error')
  }

  // ── Filter ───────────────────────────────────────────────────────────────────
  const filtered = prospects.filter(p => {
    const raw = p.raw_data || {}
    return (
      (p.contact_name || '').toLowerCase().includes(search) ||
      (p.company_name || '').toLowerCase().includes(search) ||
      (p.source_username || '').toLowerCase().includes(search) ||
      (p.instagram_username || '').toLowerCase().includes(search) ||
      (p.contact_email || '').toLowerCase().includes(search) ||
      (p.job_title || '').toLowerCase().includes(search) ||
      (p.industry || '').toLowerCase().includes(search) ||
      (raw['bio'] as string || '').toLowerCase().includes(search)
    )
  })

  const pendingCount = prospects.filter(p => p.icp_status === 'pending').length
  const passedCount = prospects.filter(p => p.icp_status === 'passed').length
  const rejectedCount = prospects.filter(p => p.icp_status === 'rejected').length

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Contacts</h1>
          <p className="page-subtitle">
            {loading ? 'Loading...' : `${prospects.length} contacts`}
            {!loading && (
              <span className="ml-3 space-x-3 text-xs text-white/30">
                <span style={{ color: '#F59E0B' }}>{pendingCount} pending</span>
                <span style={{ color: '#10B981' }}>{passedCount} passed</span>
                <span style={{ color: '#EF4444' }}>{rejectedCount} rejected</span>
              </span>
            )}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastUpdated && <span className="text-xs text-white/20">Updated {lastUpdated}</span>}

          {/* Bulk actions */}
          {selectedCount > 0 && (
            <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg" style={{ background: 'rgba(168,85,247,0.1)', border: '1px solid rgba(168,85,247,0.2)' }}>
              <span className="text-xs font-medium" style={{ color: '#A855F7' }}>{selectedCount} selected</span>
              <button
                onClick={enrichAllSelected}
                disabled={bulkEnriching}
                className="flex items-center gap-1 px-2 py-1 rounded-md text-xs font-medium transition-all hover:opacity-80 disabled:opacity-40"
                style={{ background: 'rgba(59,130,246,0.2)', color: '#60A5FA' }}
              >
                {bulkEnriching ? <Loader2 className="w-3 h-3 animate-spin" /> : <Zap className="w-3 h-3" />}
                Enrich All
              </button>
              <button
                onClick={() => setSelectedIds(new Set())}
                className="text-xs text-white/30 hover:text-white/50 transition-colors px-1"
              >
                Clear
              </button>
            </div>
          )}

          <button onClick={fetchProspects} className="btn-icon p-2" title="Refresh">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
            <input
              className="input-field pl-9 w-56"
              placeholder="Search contacts..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Info bar */}
      <div className="mb-4 px-1">
        <p className="text-xs text-white/25">
          Enrich contacts to fill missing data, then run ICP Check to move them to the Pipeline.
          Only run ICP Check when you have enough confident data (industry + country + seniority).
        </p>
      </div>

      {/* Error */}
      {error && (
        <div className="card p-4 mb-4" style={{ borderLeft: '3px solid #EF4444' }}>
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* Toast */}
      {toast && (
        <div
          className="fixed bottom-6 right-6 z-50 px-4 py-3 rounded-xl shadow-2xl text-sm font-medium"
          style={{
            background: toast.type === 'success' ? 'rgba(16,185,129,0.15)' :
                        toast.type === 'error' ? 'rgba(239,68,68,0.15)' :
                        'rgba(59,130,246,0.15)',
            color: toast.type === 'success' ? '#10B981' :
                   toast.type === 'error' ? '#EF4444' : '#60A5FA',
            border: toast.type === 'success' ? '1px solid rgba(16,185,129,0.3)' :
                    toast.type === 'error' ? '1px solid rgba(239,68,68,0.3)' :
                    '1px solid rgba(59,130,246,0.3)',
          }}
        >
          {toast.msg}
        </div>
      )}

      {/* Table */}
      <div className="card overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[1100px]">
            <thead>
              <tr className="border-b border-border-subtle">
                <th className="table-header table-cell w-10 pr-0">
                  <button onClick={selectAll} className="flex items-center justify-center w-5 h-5">
                    <Square className={`w-4 h-4 transition-colors ${selectedIds.size === prospects.length && prospects.length > 0 ? 'text-purple-400' : 'text-white/20'}`} />
                  </button>
                </th>
                <th className="table-header table-cell text-left">Contact</th>
                <th className="table-header table-cell text-left">Company</th>
                <th className="table-header table-cell text-left">Industry</th>
                <th className="table-header table-cell text-left">Country</th>
                <th className="table-header table-cell text-left">Seniority</th>
                <th className="table-header table-cell text-left">Size</th>
                <th className="table-header table-cell text-center">Web</th>
                <th className="table-header table-cell text-center">LinkedIn</th>
                <th className="table-header table-cell text-center">Instagram</th>
                <th className="table-header table-cell text-center">Twitter</th>
                <th className="table-header table-cell text-center">Email</th>
                <th className="table-header table-cell text-center">Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading ? (
                Array.from({ length: 6 }).map((_, i) => (
                  <tr key={i}>
                    <td className="table-cell"><div className="w-5 h-5 rounded bg-white/5 animate-pulse mx-auto" /></td>
                    <td className="table-cell"><div className="flex items-center gap-3"><div className="w-8 h-8 rounded-full bg-white/5 animate-pulse" /><div className="w-32 h-3 rounded bg-white/5 animate-pulse" /></div></td>
                    {[...Array(11)].map((_, j) => (
                      <td key={j} className="table-cell"><div className="w-16 h-3 rounded bg-white/5 animate-pulse" /></td>
                    ))}
                  </tr>
                ))
              ) : filtered.length === 0 ? (
                <tr>
                  <td colSpan={13} className="py-20 text-center text-white/25 text-sm">
                    {prospects.length === 0
                      ? 'No contacts yet — scrape competitor profiles to add them here'
                      : `No contacts match "${search}"`}
                  </td>
                </tr>
              ) : (
                filtered.map((p, i) => (
                  <ProspectRow
                    key={p.id}
                    prospect={p}
                    selected={selectedIds.has(p.id)}
                    onToggle={toggleSelect}
                    onEnrich={enrichProspect}
                    onEvaluate={evaluateProspect}
                    enrichState={enrichStates[p.id] || 'idle'}
                    evaluateState={evaluateStates[p.id] || 'idle'}
                    avatarColor={AVATAR_COLORS[i % AVATAR_COLORS.length]}
                  />
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      <div className="mt-3 text-xs text-white/25">
        {loading ? '' : `Showing ${filtered.length} of ${prospects.length} contacts`}
      </div>
    </div>
  )
}
