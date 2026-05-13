'use client'
import { useState, useEffect, useCallback } from 'react'
import {
  Radar,
  Instagram,
  Link2,
  Clock,
  MessageSquare,
  Plus,
  Loader2,
  RefreshCw,
  ExternalLink,
  CheckCircle2,
  AlertCircle,
  ChevronDown,
  ChevronRight,
  Heart,
  Search,
  Zap,
  Filter,
  Lightbulb,
  Wrench,
  Laugh,
  Flame,
  Tag,
} from 'lucide-react'

const VQUIL_API_URL = (process.env.NEXT_PUBLIC_VQUIL_API_URL || 'http://localhost:8008') + '/api'
const DEFAULT_ORG_ID = '00000000-0000-0000-0000-000000000001'

// ── Categories ──────────────────────────────────────────────────────────────────
const CATEGORIES = [
  { value: 'advice',         label: 'Advice',         icon: Lightbulb, color: '#60A5FA', bg: 'rgba(59,130,246,0.12)' },
  { value: 'direct_service',  label: 'Direct Service',  icon: Wrench,     color: '#A78BFA', bg: 'rgba(168,85,247,0.12)' },
  { value: 'humour',          label: 'Humour',          icon: Laugh,      color: '#FBBF24', bg: 'rgba(251,191,36,0.12)' },
  { value: 'motivation',      label: 'Motivation',      icon: Flame,      color: '#F87171', bg: 'rgba(248,113,113,0.12)' },
] as const

type CategoryValue = typeof CATEGORIES[number]['value']

function CategoryBadge({ category }: { category: string | null }) {
  if (!category) return null
  const cat = CATEGORIES.find(c => c.value === category)
  if (!cat) return null
  return (
    <span
      className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-semibold"
      style={{ background: cat.bg, color: cat.color }}
    >
      <cat.icon className="w-3 h-3" />
      {cat.label}
    </span>
  )
}

// ── Toast ────────────────────────────────────────────────────────────────────────
type ToastType = 'success' | 'error' | 'info'

interface ToastItem { id: string; message: string; type: ToastType }

function ToastContainer({ toasts }: { toasts: ToastItem[] }) {
  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 pointer-events-none">
      {toasts.map(t => (
        <div
          key={t.id}
          className="flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium shadow-lg pointer-events-auto"
          style={{
            background: t.type === 'success' ? 'rgba(16,185,129,0.12)' :
                         t.type === 'error' ? 'rgba(239,68,68,0.12)' :
                         'rgba(168,85,247,0.12)',
            color: t.type === 'success' ? '#10B981' :
                   t.type === 'error' ? '#EF4444' : '#A855F7',
            border: t.type === 'success' ? '1px solid rgba(16,185,129,0.3)' :
                    t.type === 'error' ? '1px solid rgba(239,68,68,0.3)' :
                    '1px solid rgba(168,85,247,0.3)',
            backdropFilter: 'blur(12px)',
            animation: 'toastIn 0.3s ease-out',
          }}
        >
          {t.type === 'success' ? <CheckCircle2 className="w-4 h-4 flex-shrink-0" /> :
           t.type === 'error' ? <AlertCircle className="w-4 h-4 flex-shrink-0" /> :
           <Radar className="w-4 h-4 flex-shrink-0" />}
          <span>{t.message}</span>
        </div>
      ))}
      <style>{`
        @keyframes toastIn {
          from { opacity: 0; transform: translateY(12px) scale(0.96); }
          to { opacity: 1; transform: translateY(0) scale(1); }
        }
      `}</style>
    </div>
  )
}

// ── Types ──────────────────────────────────────────────────────────────────────
interface Monitor {
  id: string
  competitor_name: string
  competitor_category: string | null
  platform: string
  profile_url: string | null
  last_scanned_at: string | null
  scan_count_total: number | null
  comment_lookback_days: number | null
  scan_days: number | null
  is_active: boolean
}

interface Comment {
  id: string
  commenter_name: string
  commenter_url: string
  comment_text: string
  comment_likes: number
  is_reply: boolean
  parent_commenter_name: string | null
  commented_at: string | null
  is_icp_passed: boolean | null
  passed_to_prospect_id: string | null
}

interface PostWithComments {
  id: string
  platform_post_id: string
  post_url: string
  post_type: string | null
  post_text: string | null
  post_text_truncated: string | null
  likes_count: number
  comments_count: number
  posted_at: string | null
  first_seen_at: string
  post_category: string | null
  comments: Comment[]
}

// ── Helpers ─────────────────────────────────────────────────────────────────────
function relativeTime(dateStr: string | null): string {
  if (!dateStr) return 'Never'
  const diff = Date.now() - new Date(dateStr).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 1) return 'Just now'
  if (mins < 60) return `${mins}m ago`
  const hours = Math.floor(mins / 60)
  if (hours < 24) return `${hours}h ago`
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}d ago`
  const months = Math.floor(days / 30)
  if (months < 12) return `${months}mo ago`
  return `${Math.floor(months / 12)}y ago`
}

function CategoryFilterBar({
  active,
  onChange,
}: {
  active: string | null
  onChange: (v: string | null) => void
}) {
  return (
    <div className="flex items-center gap-1.5 flex-wrap">
      <button
        onClick={() => onChange(null)}
        className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all"
        style={{
          background: active === null ? 'rgba(255,255,255,0.1)' : 'rgba(255,255,255,0.04)',
          color: active === null ? '#fff' : 'rgba(255,255,255,0.4)',
          border: '1px solid rgba(255,255,255,0.06)',
        }}
      >
        All
      </button>
      {CATEGORIES.map(cat => (
        <button
          key={cat.value}
          onClick={() => onChange(active === cat.value ? null : cat.value)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-all"
          style={{
            background: active === cat.value ? cat.bg : 'rgba(255,255,255,0.04)',
            color: active === cat.value ? cat.color : 'rgba(255,255,255,0.4)',
            border: `1px solid ${active === cat.value ? cat.color + '30' : 'rgba(255,255,255,0.06)'}`,
          }}
        >
          <cat.icon className="w-3 h-3" />
          {cat.label}
        </button>
      ))}
    </div>
  )
}

// ── Skeleton ────────────────────────────────────────────────────────────────────
function PostSkeletonItem() {
  return (
    <div className="px-4 py-3 animate-pulse" style={{ borderTop: '1px solid rgba(255,255,255,0.04)' }}>
      <div className="flex gap-3 mb-2">
        <div className="flex-1"><div className="w-3/4 h-3 rounded bg-white/5 mb-1.5" /><div className="w-1/2 h-3 rounded bg-white/5" /></div>
        <div className="w-16 h-3 rounded bg-white/5" />
      </div>
      <div className="flex gap-3"><div className="w-12 h-3 rounded bg-white/5" /><div className="w-12 h-3 rounded bg-white/5" /></div>
    </div>
  )
}

// ── Comment ────────────────────────────────────────────────────────────────────
function CommentItem({ comment }: { comment: Comment }) {
  return (
    <div style={comment.is_reply ? { marginLeft: '24px', borderLeft: '2px solid rgba(255,255,255,0.1)' } : { borderTop: '1px solid rgba(255,255,255,0.04)' }}>
      <div className="px-3 py-2.5">
        <div className="flex items-start justify-between gap-2">
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-0.5">
              {comment.is_reply && comment.parent_commenter_name && (
                <span className="text-[10px] text-white/30">↳ @{comment.parent_commenter_name}</span>
              )}
              {comment.is_icp_passed && (
                <span className="badge text-[10px] font-bold" style={{ background: 'rgba(16,185,129,0.15)', color: '#10B981' }}>
                  <CheckCircle2 className="w-2.5 h-2.5 inline mr-0.5" />In Pipeline
                </span>
              )}
            </div>
            {comment.commenter_url ? (
              <a href={comment.commenter_url} target="_blank" rel="noopener noreferrer"
                className="text-sm font-semibold text-white/80 hover:text-white transition-colors">
                @{comment.commenter_name}
              </a>
            ) : (
              <span className="text-sm font-semibold text-white/80">@{comment.commenter_name}</span>
            )}
            <p className="text-xs text-white/50 mt-0.5 leading-relaxed">
              {comment.comment_text.length > 150 ? comment.comment_text.slice(0, 150) + '...' : comment.comment_text}
            </p>
            {comment.comment_likes > 0 && (
              <span className="inline-flex items-center gap-1 mt-1 text-[10px]" style={{ color: 'rgba(255,255,255,0.25)' }}>
                <Heart className="w-2.5 h-2.5" />{comment.comment_likes}
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

// ── Post ────────────────────────────────────────────────────────────────────────
function PostItem({
  post,
  onClassify,
  classifyingId,
}: {
  post: PostWithComments
  onClassify: (id: string) => void
  classifyingId: string | null
}) {
  const [expanded, setExpanded] = useState(false)
  const displayText = post.post_text_truncated || post.post_text || ''
  const isClassifying = classifyingId === post.id

  return (
    <div style={{ borderTop: '1px solid rgba(255,255,255,0.04)' }}>
      <div className="px-4 py-3 flex items-start gap-3">
        <div className="flex-1 min-w-0">
          {/* Category + classify */}
          <div className="flex items-center gap-2 mb-1.5">
            <CategoryBadge category={post.post_category} />
            <button
              onClick={() => onClassify(post.id)}
              disabled={isClassifying}
              className="flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium transition-all disabled:opacity-40 hover:opacity-80"
              style={{
                background: 'rgba(255,255,255,0.04)',
                color: 'rgba(255,255,255,0.4)',
                border: '1px solid rgba(255,255,255,0.06)',
              }}
            >
              {isClassifying ? <Loader2 className="w-2.5 h-2.5 animate-spin" /> : <Tag className="w-2.5 h-2.5" />}
              Classify
            </button>
          </div>
          <p className="text-sm text-white/80 leading-snug">
            {displayText || <span style={{ color: 'rgba(255,255,255,0.3)' }}>No caption</span>}
          </p>
          <div className="flex items-center gap-3 mt-1.5">
            <span className="text-[11px]" style={{ color: 'rgba(255,255,255,0.3)' }}>{relativeTime(post.posted_at)}</span>
            {post.likes_count > 0 && (
              <span className="flex items-center gap-1 text-[11px]" style={{ color: 'rgba(255,255,255,0.3)' }}>
                <Heart className="w-3 h-3" />{post.likes_count}
              </span>
            )}
            {post.comments_count > 0 && (
              <span className="flex items-center gap-1 text-[11px]" style={{ color: 'rgba(255,255,255,0.3)' }}>
                <MessageSquare className="w-3 h-3" />{post.comments_count}
              </span>
            )}
          </div>
        </div>
        <button
          onClick={() => setExpanded(v => !v)}
          className="p-1.5 rounded-lg transition-colors hover:bg-white/[0.05]"
        >
          {expanded ? <ChevronDown className="w-3.5 h-3.5 text-white/30" /> : <ChevronRight className="w-3.5 h-3.5 text-white/30" />}
        </button>
      </div>

      {expanded && post.comments.length > 0 && (
        <div className="px-4 pb-3">
          <div className="rounded-lg overflow-hidden" style={{ background: 'rgba(0,0,0,0.15)' }}>
            {post.comments.map(c => <CommentItem key={c.id} comment={c} />)}
          </div>
        </div>
      )}
    </div>
  )
}

// ── Monitor Card ────────────────────────────────────────────────────────────────
function MonitorCard({
  monitor,
  onScrape,
  onClassifyMonitor,
  onClassifyPost,
  scrapingId,
  classifyingId,
}: {
  monitor: Monitor
  onScrape: (id: string) => void
  onClassifyMonitor: (id: string) => void
  onClassifyPost: (id: string) => void
  scrapingId: string | null
  classifyingId: string | null
}) {
  const [expanded, setExpanded] = useState(false)
  const [posts, setPosts] = useState<PostWithComments[]>([])
  const [loadingPosts, setLoadingPosts] = useState(false)
  const [postsError, setPostsError] = useState<string | null>(null)
  const [categoryFilter, setCategoryFilter] = useState<string | null>(null)
  const isScraping = scrapingId === monitor.id
  const isClassifying = classifyingId === monitor.id

  const loadPosts = useCallback(async () => {
    setLoadingPosts(true)
    setPostsError(null)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/${monitor.id}/posts-with-comments?page=1&per_page=50&org_id=${DEFAULT_ORG_ID}`
      )
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const data = await res.json()
      setPosts(Array.isArray(data) ? data : (data.data || []))
    } catch (e: any) {
      setPostsError(e.message || 'Failed to load posts')
    } finally {
      setLoadingPosts(false)
    }
  }, [monitor.id])

  const handleToggle = async () => {
    if (!expanded) {
      if (posts.length === 0) await loadPosts()
      setExpanded(true)
    } else {
      setExpanded(false)
    }
  }

  const filteredPosts = categoryFilter
    ? posts.filter(p => p.post_category === categoryFilter)
    : posts

  return (
    <div className="rounded-xl overflow-hidden transition-all duration-200"
      style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)' }}>

      {/* Header */}
      <div className="px-4 py-3 flex items-center justify-between">
        <div className="flex items-center gap-3 min-w-0">
          <Instagram className="w-4 h-4 shrink-0" style={{ color: '#C084FC' }} />
          <span className="text-sm font-semibold text-white truncate">{monitor.competitor_name}</span>
          <span className="badge text-[10px] font-bold shrink-0"
            style={{ background: 'rgba(168,85,247,0.15)', color: '#C084FC' }}>
            Instagram
          </span>
          {monitor.competitor_category && (
            <CategoryBadge category={monitor.competitor_category} />
          )}
        </div>
        <div className="flex items-center gap-2 shrink-0">
          <button onClick={handleToggle} className="p-1.5 rounded-lg transition-colors hover:bg-white/[0.05]" title={expanded ? 'Collapse' : 'Expand'}>
            {expanded ? <ChevronDown className="w-4 h-4 text-white/30" /> : <ChevronRight className="w-4 h-4 text-white/30" />}
          </button>
        </div>
      </div>

      {/* Meta row */}
      <div className="px-4 pb-3 flex items-center gap-4 flex-wrap">
        <button
          onClick={() => onScrape(monitor.id)}
          disabled={isScraping}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all"
          style={{
            background: isScraping ? 'rgba(168,85,247,0.15)' : 'rgba(168,85,247,0.2)',
            color: '#C084FC',
            border: '1px solid rgba(168,85,247,0.2)',
            opacity: isScraping ? 0.7 : 1,
          }}
        >
          {isScraping ? <><Loader2 className="w-3 h-3 animate-spin" />Scanning</> : <><Radar className="w-3 h-3" />Scan</>}
        </button>

        <button
          onClick={() => onClassifyMonitor(monitor.id)}
          disabled={isClassifying}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold transition-all"
          style={{
            background: isClassifying ? 'rgba(59,130,246,0.15)' : 'rgba(59,130,246,0.1)',
            color: '#60A5FA',
            border: '1px solid rgba(59,130,246,0.2)',
            opacity: isClassifying ? 0.7 : 1,
          }}
        >
          {isClassifying ? <><Loader2 className="w-3 h-3 animate-spin" />Classifying</> : <><Zap className="w-3 h-3" />Classify</>}
        </button>

        <div className="flex items-center gap-1.5 text-xs" style={{ color: 'rgba(255,255,255,0.35)' }}>
          <Clock className="w-3 h-3" />
          {monitor.last_scanned_at ? `Scanned ${relativeTime(monitor.last_scanned_at)}` : 'Never scanned'}
        </div>
        {monitor.profile_url && (
          <a href={monitor.profile_url} target="_blank" rel="noopener noreferrer"
            className="flex items-center gap-1 text-xs transition-colors"
            style={{ color: 'rgba(168,85,247,0.7)' }}
            onClick={e => e.stopPropagation()}>
            <ExternalLink className="w-3 h-3" />Profile
          </a>
        )}
      </div>

      <div style={{ height: '1px', background: 'rgba(255,255,255,0.04)' }} />

      {/* Posts */}
      {expanded && (
        <div>
          {/* Category filter */}
          <div className="px-4 py-2 border-b" style={{ borderColor: 'rgba(255,255,255,0.04)' }}>
            <CategoryFilterBar active={categoryFilter} onChange={setCategoryFilter} />
          </div>

          {loadingPosts ? (
            <><PostSkeletonItem /><PostSkeletonItem /></>
          ) : postsError ? (
            <div className="px-4 py-6 text-center">
              <AlertCircle className="w-5 h-5 mx-auto mb-2 text-red-400/60" />
              <p className="text-xs text-white/30">{postsError}</p>
              <button onClick={loadPosts} className="mt-2 text-xs font-medium" style={{ color: 'rgba(168,85,247,0.7)' }}>Retry</button>
            </div>
          ) : filteredPosts.length === 0 ? (
            posts.length === 0 ? (
              <div className="px-4 py-6 text-center">
                <p className="text-xs text-white/25">No posts scraped yet. Run a scan first.</p>
              </div>
            ) : (
              <div className="px-4 py-6 text-center">
                <p className="text-xs text-white/25">No posts match the selected category.</p>
              </div>
            )
          ) : (
            filteredPosts.map(post => (
              <PostItem key={post.id} post={post} onClassify={onClassifyPost} classifyingId={classifyingId} />
            ))
          )}
        </div>
      )}
    </div>
  )
}

// ── Competitor Cards Panel ───────────────────────────────────────────────────────
function CompetitorCardsPanel({
  addToast,
}: {
  addToast: (msg: string, type: ToastType) => void
}) {
  const [monitors, setMonitors] = useState<Monitor[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [scrapingId, setScrapingId] = useState<string | null>(null)
  const [classifyingId, setClassifyingId] = useState<string | null>(null)

  const fetchMonitors = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch(`${VQUIL_API_URL}/competitors?org_id=${DEFAULT_ORG_ID}`)
      if (!res.ok) throw new Error(`API error: ${res.status}`)
      const data = await res.json()
      const list = Array.isArray(data) ? data : (data.data || [])
      setMonitors(list.filter((m: Monitor) => !m.competitor_name.startsWith('_temp_')))
    } catch (e: any) {
      setError(e.message || 'Failed to fetch competitors')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchMonitors() }, [fetchMonitors])

  const handleScrape = async (monitorId: string) => {
    setScrapingId(monitorId)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/${monitorId}/scrape?org_id=${DEFAULT_ORG_ID}`,
        { method: 'POST', headers: { 'Content-Type': 'application/json' } }
      )
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}))
        throw new Error((errData as any).detail || `HTTP ${res.status}`)
      }
      const result = await res.json()
      await fetchMonitors()
      addToast(
        `Scanned — ${result.posts_found ?? 0} posts, ${result.comments_found ?? 0} comments, ${result.replies_found ?? 0} replies`,
        'success'
      )
    } catch (e: any) {
      addToast(e.message || 'Scan failed', 'error')
    } finally {
      setScrapingId(null)
    }
  }

  const handleClassifyMonitor = async (monitorId: string) => {
    setClassifyingId(monitorId)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/classify-monitor?monitor_id=${monitorId}&org_id=${DEFAULT_ORG_ID}`,
        { method: 'POST' }
      )
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const result = await res.json()
      await fetchMonitors()
      addToast(result.message || `Classified ${result.updated} posts.`, 'success')
    } catch (e: any) {
      addToast(e.message || 'Classify failed', 'error')
    } finally {
      setClassifyingId(null)
    }
  }

  // Classify a single post
  const onClassifyPost = async (postId: string) => {
    setClassifyingId(postId)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/classify-post?post_id=${postId}&org_id=${DEFAULT_ORG_ID}`,
        { method: 'POST' }
      )
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const result = await res.json()
      if (result.category) {
        addToast(`Post classified as "${result.category}"`, 'success')
      } else {
        addToast('Not enough text to classify confidently.', 'info')
      }
      // Refresh posts for the expanded monitor
      const expandedMonitor = monitors.find(m => true) // just refresh all for now
      await fetchMonitors()
    } catch (e: any) {
      addToast(e.message || 'Classify failed', 'error')
    } finally {
      setClassifyingId(null)
    }
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center justify-between mb-4">
        <div>
          <h2 className="text-lg font-bold text-white">Competitors</h2>
          <p className="text-sm text-white/35 mt-0.5">
            {loading ? 'Loading...' : `${monitors.length} competitor${monitors.length !== 1 ? 's' : ''} tracked`}
          </p>
        </div>
        <button onClick={fetchMonitors} disabled={loading}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium transition-colors disabled:opacity-30"
          style={{ color: 'rgba(255,255,255,0.4)', border: '1px solid rgba(255,255,255,0.06)' }}>
          <RefreshCw className={`w-3.5 h-3.5 ${loading ? 'animate-spin' : ''}`} />
          Refresh
        </button>
      </div>

      {error && (
        <div className="mb-4 px-4 py-3 rounded-xl text-xs"
          style={{ background: 'rgba(239,68,68,0.1)', border: '1px solid rgba(239,68,68,0.2)', color: 'rgba(239,68,68,0.9)' }}>
          <div className="flex items-center gap-2"><AlertCircle className="w-3.5 h-3.5 shrink-0" /><span>{error}</span></div>
          <p className="text-white/30 mt-1">Make sure the Vquil API is running on localhost:8000</p>
        </div>
      )}

      <div className="flex-1 overflow-y-auto space-y-3 pr-1">
        {loading ? (
          <div className="space-y-3">
            {[1, 2, 3].map(i => (
              <div key={i} className="rounded-xl animate-pulse" style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)', height: '80px' }} />
            ))}
          </div>
        ) : monitors.length === 0 ? (
          <div className="flex flex-col items-center justify-center text-center py-16 rounded-xl"
            style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)' }}>
            <div className="w-12 h-12 rounded-2xl flex items-center justify-center mb-3"
              style={{ background: 'rgba(168,85,247,0.08)' }}>
              <Radar className="w-6 h-6" style={{ color: 'rgba(168,85,247,0.4)' }} />
            </div>
            <h3 className="text-sm font-semibold text-white/50 mb-1">No competitors tracked</h3>
            <p className="text-xs text-white/25 max-w-[200px] leading-relaxed">
              Add competitors via the left panel to start monitoring.
            </p>
          </div>
        ) : (
          monitors.map(monitor => (
            <MonitorCard
              key={monitor.id}
              monitor={monitor}
              onScrape={handleScrape}
              onClassifyMonitor={handleClassifyMonitor}
              onClassifyPost={onClassifyPost}
              scrapingId={scrapingId}
              classifyingId={classifyingId}
            />
          ))
        )}
      </div>

      <div className="mt-4 px-4 py-3 rounded-xl text-xs"
        style={{ background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(255,255,255,0.05)' }}>
        <p style={{ color: 'rgba(255,255,255,0.25)' }}>
          <span className="font-medium" style={{ color: 'rgba(255,255,255,0.4)' }}>Tip:</span>{' '}
          Use Classify to categorize posts by content type. Then filter to see specific categories.
        </p>
      </div>
    </div>
  )
}

// ── Add Forms (Left) ───────────────────────────────────────────────────────────
type FormTab = 'competitor' | 'post'

function AddForms({ onCompetitorAdded }: { onCompetitorAdded?: () => void }) {
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [activeTab, setActiveTab] = useState<FormTab>('competitor')

  const [compName, setCompName] = useState('')
  const [compUrl, setCompUrl] = useState('')
  const [compScanDays, setCompScanDays] = useState(7)
  const [compCommentDays, setCompCommentDays] = useState(7)
  const [compLoading, setCompLoading] = useState(false)

  const [postUrl, setPostUrl] = useState('')
  const [postCommentDays, setPostCommentDays] = useState(7)
  const [postLoading, setPostLoading] = useState(false)

  const addToast = useCallback((message: string, type: ToastType) => {
    const id = Math.random().toString(36).slice(2)
    setToasts(prev => [...prev, { id, message, type }])
    setTimeout(() => setToasts(prev => prev.filter(t => t.id !== id)), 4000)
  }, [])

  const extractHandle = (url: string): string | null => {
    const match = url.match(/instagram\.com\/([a-zA-Z0-9._]+)/)
    return match ? match[1].replace(/\/$/, '') : null
  }

  const isValidPostUrl = (url: string): boolean =>
    /instagram\.com\/p\//.test(url) || /instagram\.com\/reel\//.test(url) || /instagram\.com\/tv\//.test(url)

  // Add competitor (no auto-scan)
  const handleAddCompetitor = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!compName.trim()) { addToast('Competitor name is required.', 'error'); return }
    const handle = extractHandle(compUrl)
    if (!handle) { addToast('Enter a valid Instagram profile URL.', 'error'); return }
    if (handle === 'p' || handle === 'reel' || handle === 'tv' || handle.startsWith('stories')) {
      addToast('Enter a profile URL, not a post URL.', 'error'); return
    }

    setCompLoading(true)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors?org_id=${DEFAULT_ORG_ID}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            competitor_name: compName.trim(),
            platform: 'instagram',
            profile_url: compUrl,
            scan_mode: 'time',
            scan_days: compScanDays,
            comment_lookback_days: compCommentDays,
          }),
        }
      )
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error((err as any).detail || `HTTP ${res.status}`)
      }
      addToast(`"${compName}" added successfully.`, 'success')
      setCompName('')
      setCompUrl('')
      onCompetitorAdded?.()
    } catch (err: any) {
      addToast(err.message || 'Something went wrong.', 'error')
    } finally {
      setCompLoading(false)
    }
  }

  // Scan (trigger scrape on existing monitor)
  const handleScanCompetitor = async (monitorId: string, name: string) => {
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/${monitorId}/scrape?org_id=${DEFAULT_ORG_ID}`,
        { method: 'POST', headers: { 'Content-Type': 'application/json' } }
      )
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error((err as any).detail || `HTTP ${res.status}`)
      }
      const data = await res.json()
      addToast(
        `${name}: ${data.posts_found ?? 0} posts, ${data.comments_found ?? 0} comments, ${data.replies_found ?? 0} replies`,
        'success'
      )
      onCompetitorAdded?.()
    } catch (err: any) {
      addToast(`Scan failed: ${err.message}`, 'error')
    }
  }

  // Scan after add (combined flow)
  const handleAddAndScan = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!compName.trim()) { addToast('Competitor name is required.', 'error'); return }
    const handle = extractHandle(compUrl)
    if (!handle) { addToast('Enter a valid Instagram profile URL.', 'error'); return }
    if (handle === 'p' || handle === 'reel' || handle === 'tv' || handle.startsWith('stories')) {
      addToast('Enter a profile URL, not a post URL.', 'error'); return
    }

    setCompLoading(true)
    try {
      const createRes = await fetch(
        `${VQUIL_API_URL}/competitors?org_id=${DEFAULT_ORG_ID}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            competitor_name: compName.trim(),
            platform: 'instagram',
            profile_url: compUrl,
            scan_mode: 'time',
            scan_days: compScanDays,
            comment_lookback_days: compCommentDays,
          }),
          signal: AbortSignal.timeout(60000),
        }
      )
      if (!createRes.ok) {
        const err = await createRes.json().catch(() => ({}))
        throw new Error((err as any).detail || `Failed to add competitor`)
      }
      const monitor = await createRes.json()
      const monitorId = monitor.id

      // Immediately trigger scan
      const scanRes = await fetch(
        `${VQUIL_API_URL}/competitors/${monitorId}/scrape?org_id=${DEFAULT_ORG_ID}`,
        { method: 'POST', headers: { 'Content-Type': 'application/json' }, signal: AbortSignal.timeout(120000) }
      )
      if (!scanRes.ok) {
        const err = await scanRes.json().catch(() => ({}))
        addToast(`"${compName}" added, but scan failed: ${(err as any).detail || scanRes.statusText}`, 'error')
      } else {
        const data = await scanRes.json()
        addToast(
          `"${compName}": ${data.posts_found ?? 0} posts, ${data.comments_found ?? 0} comments, ${data.replies_found ?? 0} replies`,
          'success'
        )
      }
      setCompName('')
      setCompUrl('')
      onCompetitorAdded?.()
    } catch (err: any) {
      addToast(err.message || 'Something went wrong.', 'error')
    } finally {
      setCompLoading(false)
    }
  }

  const handlePostSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!postUrl.trim()) { addToast('Post URL is required.', 'error'); return }
    if (!isValidPostUrl(postUrl)) { addToast('Enter a valid Instagram post URL (/p/, /reel/, or /tv/).', 'error'); return }

    setPostLoading(true)
    try {
      const res = await fetch(
        `${VQUIL_API_URL}/competitors/scrape-post?org_id=${DEFAULT_ORG_ID}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ post_url: postUrl.trim(), comment_lookback_days: postCommentDays }),
        }
      )
      if (!res.ok) {
        const err = await res.json().catch(() => ({}))
        throw new Error((err as any).detail || `Scrape failed (${res.status})`)
      }
      const data = await res.json()
      addToast(`Post scraped — ${data.comments_found ?? 0} comments, ${data.replies_found ?? 0} replies`, 'success')
      setPostUrl('')
    } catch (err: any) {
      addToast(err.message || 'Something went wrong.', 'error')
    } finally {
      setPostLoading(false)
    }
  }

  const NumberInput = ({
    label, value, onChange, min = 1, max = 21, unit,
  }: {
    label: string; value: number; onChange: (v: number) => void; min?: number; max?: number; unit?: string
  }) => (
    <div>
      <label className="block text-xs font-semibold text-white/40 mb-1.5 uppercase tracking-wider">{label}</label>
      <div className="flex items-center gap-2">
        <button
          type="button" onClick={() => onChange(Math.max(min, value - 1))}
          className="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold"
          style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.6)' }}>
          -
        </button>
        <div className="flex-1 relative">
          <input type="number" min={min} max={max} value={value}
            onChange={e => { const v = parseInt(e.target.value, 10); if (!isNaN(v)) onChange(Math.min(max, Math.max(min, v))) }}
            className="input-field text-center" />
          {unit && <span className="absolute right-3 top-1/2 -translate-y-1/2 text-xs" style={{ color: 'rgba(255,255,255,0.25)' }}>{unit}</span>}
        </div>
        <button
          type="button" onClick={() => onChange(Math.min(max, value + 1))}
          className="w-8 h-8 rounded-lg flex items-center justify-center text-sm font-bold"
          style={{ background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.6)' }}>
          +
        </button>
      </div>
      <p className="text-[10px] text-white/20 mt-1 text-center">{min}–{max}</p>
    </div>
  )

  return (
    <>
      <div className="rounded-2xl overflow-hidden"
        style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)', boxShadow: '0 4px 24px rgba(0,0,0,0.3)' }}>

        {/* Tab bar */}
        <div className="flex" style={{ borderBottom: '1px solid rgba(255,255,255,0.06)' }}>
          {([
            { key: 'competitor' as FormTab, label: 'Competitor', icon: Radar },
            { key: 'post' as FormTab, label: 'Individual Post', icon: Instagram },
          ] as const).map(({ key, label, icon: Icon }) => (
            <button
              key={key}
              onClick={() => setActiveTab(key)}
              className="flex-1 flex items-center justify-center gap-2 py-3.5 text-sm font-semibold transition-all duration-200 relative"
              style={{
                color: activeTab === key ? '#A855F7' : 'rgba(255,255,255,0.4)',
                background: activeTab === key ? 'rgba(168,85,247,0.08)' : 'transparent',
              }}
            >
              <Icon className="w-4 h-4" />
              {label}
              {activeTab === key && (
                <div className="absolute bottom-0 left-0 right-0 h-0.5" style={{ background: '#A855F7' }} />
              )}
            </button>
          ))}
        </div>

        {/* Competitor form */}
        {activeTab === 'competitor' && (
          <form onSubmit={handleAddCompetitor} className="p-5 flex flex-col gap-4">
            <div>
              <label className="block text-xs font-semibold text-white/40 mb-1.5 uppercase tracking-wider">
                Competitor Name <span style={{ color: '#EF4444' }}>*</span>
              </label>
              <div className="relative">
                <Radar className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'rgba(255,255,255,0.25)' }} />
                <input type="text" value={compName}
                  onChange={e => setCompName(e.target.value)}
                  placeholder="e.g. Speed Agency"
                  className="input-field pl-9"
                  disabled={compLoading} />
              </div>
            </div>

            <div>
              <label className="block text-xs font-semibold text-white/40 mb-1.5 uppercase tracking-wider">
                Instagram Profile URL <span style={{ color: '#EF4444' }}>*</span>
              </label>
              <div className="relative">
                <Instagram className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'rgba(255,255,255,0.25)' }} />
                <input type="url" value={compUrl}
                  onChange={e => setCompUrl(e.target.value)}
                  placeholder="https://instagram.com/competitor"
                  className="input-field pl-9 pr-9"
                  disabled={compLoading} />
                {compUrl && (
                  <button type="button"
                    onClick={() => window.open(compUrl, '_blank')}
                    className="absolute right-3 top-1/2 -translate-y-1/2"
                    style={{ color: 'rgba(255,255,255,0.3)' }}>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              {compUrl && !extractHandle(compUrl) && (
                <p className="text-[11px] mt-1.5" style={{ color: '#EF4444' }}>Enter a valid Instagram URL</p>
              )}
            </div>

            <div className="grid grid-cols-2 gap-4">
              <NumberInput label="Post Window" value={compScanDays}
                onChange={v => setCompScanDays(v)} min={1} max={21} unit="days" />
              <NumberInput label="Comment Lookback" value={compCommentDays}
                onChange={v => setCompCommentDays(v)} min={1} max={21} unit="days" />
            </div>

            {/* Two buttons: Add vs Add + Scan */}
            <div className="grid grid-cols-2 gap-2">
              <button type="submit" disabled={compLoading}
                className="py-2.5 rounded-lg text-xs font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                style={{ background: 'rgba(255,255,255,0.06)', color: 'rgba(255,255,255,0.6)', border: '1px solid rgba(255,255,255,0.08)' }}>
                {compLoading ? <Loader2 className="w-4 h-4 mx-auto animate-spin" /> : <><Plus className="w-4 h-4 inline mr-1" />Add</>}
              </button>
              <button type="button" disabled={compLoading}
                onClick={handleAddAndScan}
                className="py-2.5 rounded-lg text-xs font-semibold transition-all disabled:opacity-50 disabled:cursor-not-allowed"
                style={{ background: 'rgba(168,85,247,0.2)', color: '#C084FC', border: '1px solid rgba(168,85,247,0.2)' }}>
                {compLoading ? <Loader2 className="w-4 h-4 mx-auto animate-spin" /> : <><Plus className="w-4 h-4 inline mr-1" />Add &amp; Scan</>}
              </button>
            </div>
          </form>
        )}

        {/* Post form */}
        {activeTab === 'post' && (
          <form onSubmit={handlePostSubmit} className="p-5 flex flex-col gap-4">
            <div>
              <label className="block text-xs font-semibold text-white/40 mb-1.5 uppercase tracking-wider">
                Post / Reel URL <span style={{ color: '#EF4444' }}>*</span>
              </label>
              <div className="relative">
                <Link2 className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4" style={{ color: 'rgba(255,255,255,0.25)' }} />
                <input type="url" value={postUrl}
                  onChange={e => setPostUrl(e.target.value)}
                  placeholder="https://instagram.com/p/... or /reel/..."
                  className="input-field pl-9 pr-9"
                  disabled={postLoading} />
                {postUrl && (
                  <button type="button"
                    onClick={() => window.open(postUrl, '_blank')}
                    className="absolute right-3 top-1/2 -translate-y-1/2"
                    style={{ color: 'rgba(255,255,255,0.3)' }}>
                    <ExternalLink className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>
              {postUrl && !isValidPostUrl(postUrl) && (
                <p className="text-[11px] mt-1.5" style={{ color: '#EF4444' }}>URL must contain /p/, /reel/, or /tv/</p>
              )}
            </div>

            <NumberInput label="Comment Lookback" value={postCommentDays}
              onChange={v => setPostCommentDays(v)} min={1} max={21} unit="days" />

            <div className="flex items-start gap-2.5 p-3 rounded-xl text-xs"
              style={{ background: 'rgba(34,211,238,0.06)', border: '1px solid rgba(34,211,238,0.12)', color: 'rgba(34,211,238,0.7)' }}>
              <MessageSquare className="w-3.5 h-3.5 flex-shrink-0 mt-0.5" />
              <p>Scrapes all comments and nested replies within the lookback window.</p>
            </div>

            <button type="submit" disabled={postLoading}
              className="btn-primary flex items-center justify-center gap-2 py-2.5 disabled:opacity-50 disabled:cursor-not-allowed">
              {postLoading ? (
                <><Loader2 className="w-4 h-4 animate-spin" />Scraping...</>
              ) : (
                <><RefreshCw className="w-4 h-4" />Scrape Post</>
              )}
            </button>
          </form>
        )}
      </div>

      <ToastContainer toasts={toasts} />
    </>
  )
}

// ── Page ───────────────────────────────────────────────────────────────────────
export default function RivalOpsPage() {
  const [refreshKey, setRefreshKey] = useState(0)

  const handleRefresh = useCallback(() => {
    setRefreshKey(k => k + 1)
  }, [])

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl flex items-center justify-center"
            style={{ background: 'rgba(168,85,247,0.15)', border: '1px solid rgba(168,85,247,0.2)' }}>
            <Radar className="w-5 h-5" style={{ color: '#A855F7' }} />
          </div>
          <div>
            <h1 className="page-title">Rival Ops</h1>
            <p className="page-subtitle">
              Monitor competitors, classify content, and turn followers into pipeline leads
            </p>
          </div>
        </div>
      </div>

      {/* Two-column layout */}
      <div className="grid gap-6" style={{ gridTemplateColumns: '380px 1fr', alignItems: 'start' }}>
        {/* LEFT: Add Forms */}
        <AddForms onCompetitorAdded={handleRefresh} />

        {/* RIGHT: Competitor Cards */}
        <CompetitorCardsPanel key={refreshKey} addToast={() => {}} />
      </div>
    </div>
  )
}
