'use client'
import { useState, useEffect } from 'react'
import { Download, RefreshCw } from 'lucide-react'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip,
  ResponsiveContainer, LineChart, Line, Legend,
} from 'recharts'

// ── Types ────────────────────────────────────────────────────────────────────
interface ICPStat {
  tier: 'H1' | 'H2' | 'H3'
  label: string
  deals: number
  pipeline: number
  avgDeal: number
  winRate: number
}

interface WeeklyPipeline {
  week: string
  h1_all: number; h2_all: number; h3_all: number
  h1_qualified: number; h2_qualified: number; h3_qualified: number
  total_all: number; total_qualified: number
}

interface StageDistribution {
  stage: string
  h1: number
  h2: number
  h3: number
  total: number
}

interface ICPStatsResponse {
  icpStats: ICPStat[]
  totalPipeline: number
  totalDeals: number
  weeklyPipeline: WeeklyPipeline[]
  stageDistribution: StageDistribution[]
}

// ── Config ───────────────────────────────────────────────────────────────────
const TIER_COLORS: Record<string, string> = {
  H1: '#A855F7',
  H2: '#22D3EE',
  H3: '#3B82F6',
}

const STAGE_COLORS: Record<string, string> = {
  New: '#A855F7',
  Opened: '#C084FC',
  Replied: '#22D3EE',
  Qualified: '#3B82F6',
  Opportunity: '#F59E0B',
  Booked: '#10B981',
}

const TIER_LABELS: Record<string, string> = {
  H1: 'Tier 1 — Highest Priority',
  H2: 'Tier 2 — Mid Priority',
  H3: 'Tier 3 — Lower Priority',
}

// ── Skeleton ─────────────────────────────────────────────────────────────────
function SkeletonCard() {
  return (
    <div className="card p-5 animate-pulse">
      <div className="flex justify-between mb-4">
        <div className="w-10 h-5 rounded-md bg-white/5" />
        <div className="w-32 h-3 rounded bg-white/5" />
      </div>
      <div className="space-y-3">
        {[1, 2, 3].map(i => (
          <div key={i} className="flex justify-between">
            <div className="w-16 h-3 rounded bg-white/5" />
            <div className="w-12 h-3 rounded bg-white/5" />
          </div>
        ))}
        <div className="w-full h-1.5 rounded-full bg-white/5 mt-2" />
      </div>
    </div>
  )
}

function SkeletonChart() {
  return (
    <div className="card p-5 animate-pulse">
      <div className="w-40 h-4 rounded bg-white/5 mb-4" />
      <div className="w-full h-[220px] rounded bg-white/5" />
    </div>
  )
}

function SkeletonTable() {
  return (
    <div className="card animate-pulse">
      <div className="p-5 border-b border-border-subtle">
        <div className="w-36 h-4 rounded bg-white/5" />
      </div>
      <div className="p-5 space-y-4">
        {[1, 2, 3].map(i => (
          <div key={i} className="flex gap-8">
            <div className="w-8 h-4 rounded bg-white/5" />
            <div className="w-20 h-4 rounded bg-white/5" />
            <div className="w-24 h-4 rounded bg-white/5" />
            <div className="w-12 h-4 rounded bg-white/5" />
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Custom Tooltip ────────────────────────────────────────────────────────────
const CustomTooltip = ({ active, payload, label }: any) => {
  if (!active || !payload?.length) return null
  return (
    <div className="card p-3 text-xs" style={{ minWidth: 120 }}>
      <p className="text-white/60 font-semibold mb-2">{label}</p>
      {payload.map((p: any, i: number) => (
        <p key={i} style={{ color: p.color }}>{p.name}: {typeof p.value === 'number' ? p.value.toLocaleString() : p.value}</p>
      ))}
    </div>
  )
}

// ── Page ─────────────────────────────────────────────────────────────────────
export default function ICPReportsPage() {
  const [stats, setStats] = useState<ICPStatsResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<string | null>(null)

  const fetchStats = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await fetch('/api/icp-stats')
      if (!res.ok) throw new Error(`API error: ${res.status}`)
      const data: ICPStatsResponse = await res.json()
      setStats(data)
      setLastUpdated(new Date().toLocaleTimeString())
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchStats() }, [])

  const formatGBP = (n: number) =>
    n >= 1000 ? `£${(n / 1000).toFixed(0)}K` : `£${n}`

  const hasData = stats && stats.totalDeals > 0

  return (
    <div>
      {/* Header */}
      <div className="page-header">
        <div>
          <h1 className="page-title">ICP Reports</h1>
          <p className="page-subtitle">
            {loading
              ? 'Loading pipeline data...'
              : hasData
                ? `${stats.totalDeals} deals in pipeline · ${formatGBP(stats.totalPipeline)} total`
                : 'No deals yet — import prospects from the pipeline'}
          </p>
        </div>
        <div className="flex items-center gap-3">
          {lastUpdated && (
            <span className="text-xs text-white/20">Updated {lastUpdated}</span>
          )}
          <button
            onClick={fetchStats}
            className="btn-icon p-2"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <select className="input-field w-40 text-sm">
            <option>Last 30 days</option>
            <option>Last 90 days</option>
            <option>This year</option>
          </select>
          <button className="btn-ghost flex items-center gap-2 text-sm">
            <Download className="w-4 h-4" />Export
          </button>
        </div>
      </div>

      {/* Error */}
      {error && (
        <div className="card p-4 mb-6 border-red-500/20" style={{ borderLeft: '3px solid #EF4444' }}>
          <p className="text-sm text-red-400">
            <strong>Connection error:</strong> {error}
          </p>
          <p className="text-xs text-white/40 mt-1">
            Make sure the Supabase table exists. Run the deals_import.sql in Supabase Dashboard &gt; SQL Editor.
          </p>
        </div>
      )}

      {/* Empty State */}
      {!loading && !hasData && !error && (
        <div className="card p-12 text-center">
          <div className="w-12 h-12 rounded-full mx-auto mb-4 flex items-center justify-center" style={{ background: 'rgba(168,85,247,0.1)' }}>
            <BarChart className="w-6 h-6" style={{ color: '#A855F7' }} />
          </div>
          <h3 className="text-lg font-semibold mb-2">No processed deals yet</h3>
          <p className="text-sm text-white/40 mb-4 max-w-md mx-auto">
            Your pipeline has {44} deals, but they haven&apos;t been scored through the ICP pipeline yet. Run <code className="text-purple-300">pipeline_import.py</code> to score and tier them, then they&apos;ll appear here.
          </p>
          <div className="flex items-center gap-3 justify-center">
            <div className="card p-3 text-left" style={{ background: 'rgba(255,255,255,0.03)' }}>
              <p className="text-xs text-white/40 mb-1">Run in terminal:</p>
              <code className="text-xs text-purple-300">python pipeline_import.py --sql</code>
            </div>
            <span className="text-white/20">or</span>
            <div className="card p-3 text-left" style={{ background: 'rgba(255,255,255,0.03)' }}>
              <p className="text-xs text-white/40 mb-1">Push directly:</p>
              <code className="text-xs text-purple-300">python pipeline_import.py --push</code>
            </div>
          </div>
        </div>
      )}

      {/* ICP Segmentation Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        {loading
          ? [1, 2, 3].map(i => <SkeletonCard key={i} />)
          : (stats?.icpStats ?? []).map(icp => (
            <div key={icp.tier} className="card p-5">
              <div className="flex items-center justify-between mb-4">
                <span
                  className="badge text-sm font-bold"
                  style={{ background: `${TIER_COLORS[icp.tier]}22`, color: TIER_COLORS[icp.tier] }}
                >
                  {icp.tier}
                </span>
                <span className="text-xs text-white/30">{icp.label}</span>
              </div>
              <div className="space-y-3">
                {[
                  { l: 'Deals', v: icp.deals },
                  { l: 'Pipeline', v: formatGBP(icp.pipeline) },
                  { l: 'Avg Deal', v: formatGBP(icp.avgDeal) },
                ].map(r => (
                  <div key={r.l} className="flex justify-between">
                    <span className="text-xs text-white/40">{r.l}</span>
                    <span className="text-sm font-semibold">{r.v}</span>
                  </div>
                ))}
                <div>
                  <div className="flex justify-between mb-1">
                    <span className="text-xs text-white/40">Booked</span>
                    <span className="text-sm font-semibold">{icp.winRate}%</span>
                  </div>
                  <div className="w-full h-1.5 rounded-full" style={{ background: 'rgba(255,255,255,0.08)' }}>
                    <div
                      className="h-full rounded-full transition-all duration-500"
                      style={{ width: `${icp.winRate}%`, background: TIER_COLORS[icp.tier] }}
                    />
                  </div>
                </div>
              </div>
            </div>
          ))}
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        {loading ? (
          <>
            <SkeletonChart />
            <SkeletonChart />
          </>
        ) : (
          <>
            {/* Pipeline Trends */}
            <div className="card p-5 overflow-hidden">
              <div className="flex items-center justify-between mb-2 min-w-0">
                <p className="section-title shrink-0">Pipeline Value — Weekly (GBP)</p>
                <div className="flex items-center gap-4 text-xs shrink-0">
                  <span className="flex items-center gap-1.5">
                    <span className="w-4 h-px border-t-2 border-dotted inline-block" style={{ borderColor: '#A855F7' }} />
                    <span className="text-white/40">All Pipeline</span>
                  </span>
                  <span className="flex items-center gap-1.5">
                    <span className="w-4 h-px border-t-2 border-solid inline-block" style={{ borderColor: '#A855F7' }} />
                    <span className="text-white/40">Qualified</span>
                  </span>
                </div>
              </div>
              <ResponsiveContainer width="100%" height={220}>
                <LineChart data={stats?.weeklyPipeline ?? []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                  <XAxis dataKey="week" tick={{ fill: 'rgba(255,255,255,0.4)', fontSize: 10 }} tickLine={false} interval="preserveStartEnd" />
                  <YAxis tick={{ fill: 'rgba(255,255,255,0.4)', fontSize: 11 }} tickLine={false} axisLine={false} />
                  <Tooltip content={<CustomTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 11, color: 'rgba(255,255,255,0.4)' }} />
                  {/* H1 */}
                  <Line type="monotone" dataKey="h1_all" name="H1 All" stroke="#A855F7" strokeWidth={1.5} strokeDasharray="5 3" dot={{ r: 2 }} />
                  <Line type="monotone" dataKey="h1_qualified" name="H1 Qualified" stroke="#A855F7" strokeWidth={2} dot={{ r: 3 }} />
                  {/* H2 */}
                  <Line type="monotone" dataKey="h2_all" name="H2 All" stroke="#22D3EE" strokeWidth={1.5} strokeDasharray="5 3" dot={{ r: 2 }} />
                  <Line type="monotone" dataKey="h2_qualified" name="H2 Qualified" stroke="#22D3EE" strokeWidth={2} dot={{ r: 3 }} />
                  {/* H3 */}
                  <Line type="monotone" dataKey="h3_all" name="H3 All" stroke="#3B82F6" strokeWidth={1.5} strokeDasharray="5 3" dot={{ r: 2 }} />
                  <Line type="monotone" dataKey="h3_qualified" name="H3 Qualified" stroke="#3B82F6" strokeWidth={2} dot={{ r: 3 }} />
                </LineChart>
              </ResponsiveContainer>
            </div>

            {/* Stage Distribution */}
            <div className="card p-5 overflow-hidden">
              <p className="section-title mb-4">Deals by Stage</p>
              <ResponsiveContainer width="100%" height={220}>
                <BarChart data={stats?.stageDistribution ?? []} barSize={40} barGap={4}>
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(255,255,255,0.04)" />
                  <XAxis dataKey="stage" tick={{ fill: 'rgba(255,255,255,0.4)', fontSize: 10 }} tickLine={false} />
                  <YAxis tick={{ fill: 'rgba(255,255,255,0.4)', fontSize: 11 }} tickLine={false} axisLine={false} />
                  <Tooltip content={<CustomTooltip />} />
                  <Legend wrapperStyle={{ fontSize: 11, color: 'rgba(255,255,255,0.4)' }} />
                  <Bar dataKey="h1" name="H1" fill="#A855F7" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="h2" name="H2" fill="#22D3EE" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="h3" name="H3" fill="#3B82F6" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </div>

      {/* Deal Table */}
      {!loading && hasData && (
        <div className="card overflow-x-auto">
          <div className="p-5 border-b border-border-subtle">
            <p className="section-title">Deal Breakdown by Tier</p>
          </div>
          <div className="overflow-x-auto">
          <table className="w-full min-w-[700px]">
            <thead>
              <tr className="border-b border-border-subtle">
                {['Tier', 'Total Deals', 'Pipeline Value', 'Booked', 'Active', 'Avg Deal', 'Win Rate'].map(h => (
                  <th key={h} className={`table-header table-cell whitespace-nowrap ${['Total Deals', 'Pipeline Value', 'Booked', 'Active', 'Avg Deal', 'Win Rate'].includes(h) ? 'text-right' : 'text-left'}`}>
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {(stats?.icpStats ?? []).map(row => (
                <tr key={row.tier} className="table-row">
                  <td className="table-cell">
                    <span className="badge text-xs font-bold" style={{ background: `${TIER_COLORS[row.tier]}22`, color: TIER_COLORS[row.tier] }}>
                      {row.tier}
                    </span>
                  </td>
                  <td className="table-cell text-right font-medium">{row.deals}</td>
                  <td className="table-cell text-right font-medium">{formatGBP(row.pipeline)}</td>
                  <td className="table-cell text-right">
                    <span className="badge-green text-xs">{Math.max(0, Math.round(row.deals * row.winRate / 100))}</span>
                  </td>
                  <td className="table-cell text-right">
                    <span className="badge-cyan text-xs">{Math.max(0, row.deals - Math.round(row.deals * row.winRate / 100))}</span>
                  </td>
                  <td className="table-cell text-right font-medium">{formatGBP(row.avgDeal)}</td>
                  <td className="table-cell text-right">
                    <span className="text-sm font-semibold" style={{ color: row.winRate > 25 ? '#10B981' : row.winRate > 15 ? '#F59E0B' : '#EF4444' }}>
                      {row.winRate}%
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          </div>
        </div>
      )}

      {loading && <SkeletonTable />}
    </div>
  )
}
