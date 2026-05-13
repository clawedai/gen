'use client'
import { useState, useEffect, useCallback } from 'react'
import { Search, RefreshCw, ExternalLink, Globe, Mail, Phone, Linkedin, Instagram, Twitter, ArrowRight, Loader2 } from 'lucide-react'
import { createClient } from '@supabase/supabase-js'
import ComposerModal from '@/components/email/ComposerModal'

const DEFAULT_ORG_ID = '00000000-0000-0000-0000-000000000001'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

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
  raw_data: Record<string, unknown>
  linkedin_url?: string | null
  instagram_handle?: string | null
  twitter_handle?: string | null
  industry?: string | null
  country?: string | null
  seniority_level?: string | null
  created_at: string
}

const AVATAR_COLORS = ['#A855F7', '#22D3EE', '#10B981', '#F59E0B', '#3B82F6', '#EF4444', '#EC4899', '#8B5CF6']

function initials(name: string) {
  return name.split(' ').map(w => w[0]).join('').toUpperCase().slice(0, 2)
}

export default function LeadsPage() {
  const [prospects, setProspects] = useState<Prospect[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [search, setSearch] = useState('')
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)
  const [activeLead, setActiveLead] = useState<Prospect | null>(null)

  const fetchProspects = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const { data, error: sbErr } = await supabase
        .from('quantrix_prospects')
        .select('*')
        .eq('icp_status', 'passed')
        .order('updated_at', { ascending: false })
        .limit(200)
      if (sbErr) throw new Error(sbErr.message)
      const enriched = (data || []).map((p) => {
        const rd = (p.raw_data || {}) as Record<string, unknown>
        return {
          ...p,
          linkedin_url: (p.linkedin_url as string) ?? (rd['linkedin_url'] as string) ?? null,
          instagram_handle: (p.instagram_handle as string) ?? (rd['instagram_username'] as string) ?? null,
          twitter_handle: (p.twitter_handle as string) ?? (rd['twitter_username'] as string) ?? null,
          industry: (p.industry as string) ?? (rd['industry'] as string) ?? null,
          country: (p.country as string) ?? (rd['country'] as string) ?? null,
          seniority_level: (p.seniority_level as string) ?? (rd['seniority_level'] as string) ?? null,
        } as Prospect
      })
      setProspects(enriched)
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchProspects() }, [fetchProspects])

  const handleEmailSent = useCallback((messageId: string) => {
    setActiveLead(null)
    fetchProspects()
  }, [fetchProspects])

  // Stable close handler — useCallback to prevent new reference on every render
  const handleClose = useCallback(() => {
    setActiveLead(null)
  }, [])

  const filtered = prospects.filter(p => {
    const q = search.toLowerCase()
    return (
      (p.contact_name || '').toLowerCase().includes(q) ||
      (p.company_name || '').toLowerCase().includes(q) ||
      (p.contact_email || '').toLowerCase().includes(q) ||
      (p.job_title || '').toLowerCase().includes(q)
    )
  })

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">Leads</h1>
          <p className="page-subtitle">
            {loading ? 'Loading...' : `${filtered.length} ICP-passed leads`}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastUpdated && <span className="text-xs text-white/20">Updated {lastUpdated}</span>}
          <button onClick={fetchProspects} className="btn-icon p-2" title="Refresh">
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
            <input
              className="input-field pl-9 w-56"
              placeholder="Search leads..."
              value={search}
              onChange={e => setSearch(e.target.value)}
            />
          </div>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="card p-4 mb-4" style={{ borderLeft: '3px solid #EF4444', borderColor: '#EF4444/20' }}>
          <p className="text-sm text-red-400">{error}</p>
        </div>
      )}

      {/* Table */}
      <div className="card overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-border-subtle">
              <th className="table-header table-cell text-left">Contact</th>
              <th className="table-header table-cell text-left">Company</th>
              <th className="table-header table-cell text-left">Position</th>
              <th className="table-header table-cell text-left">Industry</th>
              <th className="table-header table-cell text-left">Website</th>
              <th className="table-header table-cell text-center">LinkedIn</th>
              <th className="table-header table-cell text-center">Instagram</th>
              <th className="table-header table-cell text-center">Twitter</th>
              <th className="table-header table-cell text-left">Phone</th>
              <th className="table-header table-cell text-left">Email</th>
              <th className="table-header table-cell text-center">Email</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              Array.from({ length: 5 }).map((_, i) => (
                <tr key={i} className="table-row">
                  <td className="table-cell"><div className="flex items-center gap-3"><div className="w-8 h-8 rounded-full bg-white/5 animate-pulse" /><div className="w-24 h-3 rounded bg-white/5 animate-pulse" /></div></td>
                  <td className="table-cell"><div className="w-20 h-3 rounded bg-white/5 animate-pulse" /></td>
                  <td className="table-cell"><div className="w-24 h-3 rounded bg-white/5 animate-pulse" /></td>
                  <td className="table-cell"><div className="w-16 h-3 rounded bg-white/5 animate-pulse" /></td>
                  <td className="table-cell"><div className="w-5 h-5 rounded bg-white/5 animate-pulse mx-auto" /></td>
                  <td className="table-cell"><div className="w-5 h-5 rounded bg-white/5 animate-pulse mx-auto" /></td>
                  <td className="table-cell"><div className="w-16 h-3 rounded bg-white/5 animate-pulse" /></td>
                  <td className="table-cell"><div className="w-24 h-3 rounded bg-white/5 animate-pulse" /></td>
                  <td className="table-cell"><div className="w-12 h-7 rounded bg-white/5 animate-pulse mx-auto" /></td>
                </tr>
              ))
            ) : filtered.length === 0 ? (
              <tr>
                <td colSpan={12} className="py-16 text-center text-white/30 text-sm">
                  No ICP-passed leads yet. Enrich contacts in the Contacts page, then they&apos;ll appear here when they pass ICP.
                </td>
              </tr>
            ) : (
              filtered.map((p, i) => {
                const name = p.contact_name || '—'
                const company = p.company_name || '—'
                const email = p.contact_email || '—'
                const title = p.job_title || '—'
                const domain = p.domain || '—'
                return (
                  <tr key={p.id} className="table-row">
                    <td className="table-cell">
                      <div className="flex items-center gap-3">
                        <div
                          className="w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white shrink-0"
                          style={{ background: AVATAR_COLORS[i % AVATAR_COLORS.length] }}
                        >
                          {initials(name)}
                        </div>
                        <div>
                          <p className="font-medium text-sm text-white">{name}</p>
                          <p className="text-xs text-white/30">{p.scrape_source || 'manual'}</p>
                        </div>
                      </div>
                    </td>
                    <td className="table-cell"><span className="text-sm text-white/70">{company}</span></td>
                    <td className="table-cell"><span className="text-sm text-white/60">{title}</span></td>
                    <td className="table-cell">
                      {p.industry ? (
                        <span className="text-xs px-2 py-0.5 rounded-full" style={{ background: 'rgba(255,255,255,0.05)', color: 'rgba(255,255,255,0.5)' }}>
                          {p.industry}
                        </span>
                      ) : (
                        <span className="text-white/15">—</span>
                      )}
                    </td>
                    <td className="table-cell">
                      {domain && domain !== '—' ? (
                        <a
                          href={`https://${domain}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 text-sm text-white/50 hover:text-white/80 transition-colors"
                        >
                          <Globe className="w-3.5 h-3.5" />
                          {domain}
                        </a>
                      ) : (
                        <span className="text-sm text-white/20">—</span>
                      )}
                    </td>
                    <td className="table-cell text-center">
                      {p.linkedin_url ? (
                        <a
                          href={p.linkedin_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center justify-center w-7 h-7 rounded-lg hover:bg-white/5 transition-colors"
                        >
                          <Linkedin className="w-4 h-4" style={{ color: '#0A66C2' }} />
                        </a>
                      ) : (
                        <span className="text-white/15">—</span>
                      )}
                    </td>
                    <td className="table-cell text-center">
                      {p.instagram_handle ? (
                        <a
                          href={`https://instagram.com/${p.instagram_handle.replace('@', '')}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center justify-center w-7 h-7 rounded-lg hover:bg-white/5 transition-colors"
                        >
                          <Instagram className="w-4 h-4" style={{ color: '#E1306C' }} />
                        </a>
                      ) : (
                        <span className="text-white/15">—</span>
                      )}
                    </td>
                    <td className="table-cell text-center">
                      {p.twitter_handle ? (
                        <a
                          href={`https://twitter.com/${p.twitter_handle.replace('@', '')}`}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center justify-center w-7 h-7 rounded-lg hover:bg-white/5 transition-colors"
                        >
                          <Twitter className="w-4 h-4 text-white/40" />
                        </a>
                      ) : (
                        <span className="text-white/15">—</span>
                      )}
                    </td>
                    <td className="table-cell">
                      {p.phone ? (
                        <a
                          href={`tel:${p.phone}`}
                          className="inline-flex items-center gap-1 text-sm text-white/60 hover:text-white/80 transition-colors"
                        >
                          <Phone className="w-3.5 h-3.5" />
                          {p.phone}
                        </a>
                      ) : (
                        <span className="text-sm text-white/20">—</span>
                      )}
                    </td>
                    <td className="table-cell">
                      {email && email !== '—' ? (
                        <a
                          href={`mailto:${email}`}
                          className="inline-flex items-center gap-1 text-sm text-white/60 hover:text-white/80 transition-colors"
                        >
                          <Mail className="w-3.5 h-3.5" />
                          {email}
                        </a>
                      ) : (
                        <span className="text-sm text-white/20">—</span>
                      )}
                    </td>
                    <td className="table-cell text-center">
                      {email && email !== '—' ? (
                        <button
                          onClick={() => setActiveLead(p)}
                          className="px-3 py-1.5 rounded-lg text-xs font-semibold text-white transition-all duration-150 hover:opacity-90"
                          style={{ background: 'linear-gradient(135deg, #A855F7, #9333EA)' }}
                        >
                          Email
                        </button>
                      ) : (
                        <span className="text-white/15">—</span>
                      )}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      <div className="mt-3 text-xs text-white/30">
        Showing {filtered.length} of {prospects.length} ICP-passed leads
      </div>

      {/* Email Composer Modal */}
      {activeLead && (
        <ComposerModal
          lead={{
            id: activeLead.id,
            contact_name: activeLead.contact_name,
            company_name: activeLead.company_name,
            contact_email: activeLead.contact_email,
            domain: activeLead.domain,
            phone: activeLead.phone,
            raw_data: activeLead.raw_data,
          }}
          onClose={handleClose}
          onSent={handleEmailSent}
        />
      )}
    </div>
  )
}
