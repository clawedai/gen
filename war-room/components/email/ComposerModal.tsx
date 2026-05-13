'use client'
import { useState, useEffect, useCallback } from 'react'
import {
  Mail,
  Globe,
  Linkedin,
  Instagram,
  Twitter,
  Phone,
  X,
  Send,
  Loader2,
} from 'lucide-react'

// ─── Types ────────────────────────────────────────────────────────────────────

interface ComposerModalProps {
  lead: {
    id: string
    contact_name: string | null
    company_name: string | null
    contact_email: string | null
    domain: string | null
    phone: string | null
    raw_data: Record<string, unknown>
  }
  onClose: () => void
  onSent: (messageId: string) => void
}

interface IntelItem {
  label: string
  value: string | null | undefined
  icon: React.ComponentType<{ className?: string; style?: React.CSSProperties }>
  href?: string
  tel?: boolean
}

// ─── Constants ────────────────────────────────────────────────────────────────

const VQUIL_API_BASE = (process.env.NEXT_PUBLIC_VQUIL_API_URL || 'http://localhost:8008') + '/api'

// ─── Main Component ───────────────────────────────────────────────────────────

export default function ComposerModal({ lead, onClose, onSent }: ComposerModalProps) {
  const [subject, setSubject] = useState('')
  const [body, setBody] = useState('')
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)

  // Escape key closes the modal
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  }, [onClose])

  // Prevent body scroll while modal is open
  useEffect(() => {
    const prev = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => { document.body.style.overflow = prev }
  }, [])

  const handleSend = useCallback(async () => {
    if (!subject.trim() || !body.trim()) return

    setSending(true)
    setError(null)

    try {
      // Step 1 — Create a deal in the War Room via the Next.js API route
      // This gives us a deal_id to attach the email to
      const dealRes = await fetch('/api/deals', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_name: lead.company_name ?? null,
          contact_name: lead.contact_name ?? null,
          contact_email: lead.contact_email ?? null,
          domain: lead.domain ?? null,
          instagram_handle: ((lead.raw_data ?? {}).instagram_handle as string) ?? null,
          phone: lead.phone ?? null,
          icp_tier: 'H2',
          deal_value_gbp: 0,
          stage: 'New',
          source: 'email_composer',
          contact_status: 'processed',
        }),
      })

      if (!dealRes.ok) {
        const err = await dealRes.json()
        throw new Error(err.error ?? `Failed to create deal (${dealRes.status})`)
      }

      const { deal } = await dealRes.json()
      const dealId: string = deal.id

      // Step 2 — Send the email via the Vquil API
      const emailRes = await fetch(`${VQUIL_API_BASE}/email/send`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          deal_id: dealId,
          subject: subject.trim(),
          body_text: body.trim(),
        }),
      })

      if (!emailRes.ok) {
        const err = await emailRes.json()
        throw new Error(err.detail ?? `Failed to send email (${emailRes.status})`)
      }

      const emailResult = await emailRes.json()
      onSent(emailResult.message_id ?? dealId)
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'An unexpected error occurred')
    } finally {
      setSending(false)
    }
  }, [subject, body, lead, onSent])

  // ── Derived lead data ───────────────────────────────────────────────────────

  const contactName = lead.contact_name ?? 'Unknown Contact'
  const rawData = lead.raw_data ?? {}
  const jobTitle = (rawData.job_title as string) ?? null
  const companyName = lead.company_name ?? null
  const rawLinkedin = (rawData.linkedin_url as string) ?? null
  const rawInstagram = (rawData.instagram_handle as string) ?? null
  const rawTwitter = (rawData.twitter_handle as string) ?? null
  const companySize = (rawData.company_size as string) ?? null
  const industry = (rawData.industry as string) ?? null

  const intelItems: IntelItem[] = [
    {
      label: 'Email',
      value: lead.contact_email,
      icon: Mail,
      href: lead.contact_email ? `mailto:${lead.contact_email}` : undefined,
    },
    {
      label: 'Website',
      value: lead.domain,
      icon: Globe,
      href: lead.domain ? (lead.domain.startsWith('http') ? lead.domain : `https://${lead.domain}`) : undefined,
    },
    {
      label: 'LinkedIn',
      value: rawLinkedin,
      icon: Linkedin,
      href: rawLinkedin ?? undefined,
    },
    {
      label: 'Instagram',
      value: rawInstagram,
      icon: Instagram,
      href: rawInstagram ? `https://instagram.com/${rawInstagram.replace('@', '')}` : undefined,
    },
    {
      label: 'Twitter',
      value: rawTwitter,
      icon: Twitter,
      href: rawTwitter ? `https://twitter.com/${rawTwitter.replace('@', '')}` : undefined,
    },
    {
      label: 'Phone',
      value: lead.phone,
      icon: Phone,
      tel: true,
    },
  ]

  const headerSubtitle = [contactName, jobTitle, companyName]
    .filter(Boolean)
    .join(' — ')

  const canSend = subject.trim().length > 0 && body.trim().length > 0 && !sending

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 z-50"
        style={{ backgroundColor: 'rgba(0,0,0,0.65)' }}
        onClick={onClose}
      />

      {/* Modal */}
      <div
        data-testid="composer-modal"
        className="fixed z-50 flex flex-col overflow-hidden rounded-xl"
        style={{
          top: '50%',
          left: '50%',
          transform: 'translate(-50%, -50%)',
          width: '740px',
          maxWidth: '95vw',
          maxHeight: '85vh',
          backgroundColor: '#1A1A24',
          border: '1px solid rgba(255,255,255,0.08)',
          boxShadow: '0 24px 64px rgba(0,0,0,0.6), 0 0 0 1px rgba(255,255,255,0.04)',
        }}
        onClick={e => e.stopPropagation()}
      >
        {/* ── Header ──────────────────────────────────────────────────────── */}
        <div
          className="flex items-center justify-between shrink-0 px-5 py-4"
          style={{ borderBottom: '1px solid rgba(255,255,255,0.07)' }}
        >
          <div className="flex items-center gap-2.5 min-w-0">
            <Mail className="w-4 h-4 shrink-0" style={{ color: '#A855F7' }} />
            <h2 className="text-sm font-semibold text-white truncate">Send Email</h2>
            {headerSubtitle && (
              <>
                <span className="text-white/20 shrink-0">—</span>
                <span className="text-sm text-white/50 truncate">{headerSubtitle}</span>
              </>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-lg shrink-0 transition-all duration-150 hover:bg-white/5"
            style={{ color: 'rgba(255,255,255,0.4)' }}
            aria-label="Close"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* ── Body: compose + intel side-by-side ─────────────────────────── */}
        <div className="flex flex-1 overflow-hidden" style={{ minHeight: 0 }}>

          {/* Left — compose area */}
          <div className="flex-1 flex flex-col overflow-y-auto px-5 py-4">
            {/* Subject */}
            <input
              type="text"
              className="input-field text-sm mb-3"
              placeholder="Subject line..."
              value={subject}
              onChange={e => setSubject(e.target.value)}
              disabled={sending}
              autoFocus
            />

            {/* Divider */}
            <div className="h-px mb-3" style={{ backgroundColor: 'rgba(255,255,255,0.06)' }} />

            {/* Body textarea */}
            <textarea
              className="w-full flex-1 text-sm text-white outline-none resize-none placeholder:text-white/20"
              style={{
                backgroundColor: 'transparent',
                minHeight: '300px',
              }}
              placeholder="Write your message..."
              value={body}
              onChange={e => setBody(e.target.value)}
              disabled={sending}
            />
          </div>

          {/* Divider */}
          <div
            className="w-px shrink-0"
            style={{ backgroundColor: 'rgba(255,255,255,0.06)' }}
          />

          {/* Right — Lead Intel panel */}
          <div
            className="w-64 shrink-0 overflow-y-auto p-4"
            style={{ backgroundColor: '#12121A' }}
          >
            <p
              className="text-xs font-semibold uppercase tracking-wider mb-3 pb-2"
              style={{ color: 'rgba(255,255,255,0.3)', borderBottom: '1px solid rgba(255,255,255,0.06)' }}
            >
              Lead Intel
            </p>

            {/* Contact + company */}
            <div className="mb-4">
              <p className="text-sm font-semibold text-white leading-snug">
                {contactName}
              </p>
              {jobTitle && (
                <p className="text-xs text-white/50 mt-0.5 leading-snug">{jobTitle}</p>
              )}
              {companyName && (
                <p className="text-xs text-white/40 mt-0.5 leading-snug">{companyName}</p>
              )}
            </div>

            {/* Intel rows */}
            <div className="space-y-2.5">
              {intelItems.map(item => {
                if (!item.value) return null
                const content = (
                  <div className="flex items-center gap-2.5">
                    <item.icon
                      className="w-3.5 h-3.5 shrink-0"
                      style={{ color: 'rgba(168,85,247,0.8)' }}
                    />
                    <span className="text-xs text-white/70 truncate">{item.value}</span>
                  </div>
                )

                if (item.href) {
                  return (
                    <a
                      key={item.label}
                      href={item.href}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="block hover:opacity-80 transition-opacity"
                    >
                      {content}
                    </a>
                  )
                }

                if (item.tel) {
                  return (
                    <a
                      key={item.label}
                      href={`tel:${item.value}`}
                      className="block hover:opacity-80 transition-opacity"
                    >
                      {content}
                    </a>
                  )
                }

                return (
                  <div key={item.label} className="flex items-center gap-2.5">
                    <item.icon
                      className="w-3.5 h-3.5 shrink-0"
                      style={{ color: 'rgba(168,85,247,0.8)' }}
                    />
                    <span className="text-xs text-white/70 truncate">{item.value}</span>
                  </div>
                )
              })}

              {/* Enrichment metadata */}
              {(companySize || industry) && (
                <>
                  <div
                    className="h-px my-2"
                    style={{ backgroundColor: 'rgba(255,255,255,0.06)' }}
                  />
                  {industry && (
                    <div>
                      <p className="text-[10px] text-white/25 uppercase tracking-wider mb-1">Industry</p>
                      <p className="text-xs text-white/60">{industry}</p>
                    </div>
                  )}
                  {companySize && (
                    <div className="mt-2">
                      <p className="text-[10px] text-white/25 uppercase tracking-wider mb-1">Size</p>
                      <p className="text-xs text-white/60">{companySize}</p>
                    </div>
                  )}
                </>
              )}
            </div>
          </div>
        </div>

        {/* ── Footer ──────────────────────────────────────────────────────── */}
        <div
          className="flex items-center justify-between shrink-0 px-5 py-3"
          style={{ borderTop: '1px solid rgba(255,255,255,0.07)' }}
        >
          {/* Character count */}
          <span className="text-xs" style={{ color: 'rgba(255,255,255,0.25)' }}>
            {body.length} chars
          </span>

          {/* Error message */}
          {error && (
            <p className="text-xs mx-auto" style={{ color: '#EF4444' }}>
              {error}
            </p>
          )}

          {/* Right side: cancel + send */}
          <div className="flex items-center gap-2">
            <button
              onClick={onClose}
              className="px-4 py-2 rounded-lg text-sm font-medium transition-all duration-150"
              style={{
                color: 'rgba(255,255,255,0.5)',
                backgroundColor: 'transparent',
                border: '1px solid rgba(255,255,255,0.08)',
              }}
              disabled={sending}
            >
              Cancel
            </button>
            <button
              onClick={handleSend}
              disabled={!canSend}
              className="flex items-center gap-2 px-5 py-2 rounded-lg text-sm font-semibold text-white transition-all duration-150 disabled:opacity-35"
              style={{
                background: 'linear-gradient(135deg, #A855F7 0%, #9333EA 100%)',
                boxShadow: '0 0 14px rgba(168,85,247,0.25)',
              }}
            >
              {sending ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  Sending...
                </>
              ) : (
                <>
                  <Send className="w-3.5 h-3.5" />
                  Send Email
                </>
              )}
            </button>
          </div>
        </div>
      </div>
    </>
  )
}
