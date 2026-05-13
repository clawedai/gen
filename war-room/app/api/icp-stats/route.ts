import { NextResponse } from 'next/server'
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

// quantrix_prospects columns: icp_status, icp_score, icp_signals, scrape_source, created_at
export async function GET() {
  const { data, error } = await supabase
    .from('quantrix_prospects')
    .select('icp_status, icp_score, scrape_source, updated_at')

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })

  const rows = data || []

  const byStatus = {
    passed: rows.filter(r => r.icp_status === 'passed').length,
    rejected: rows.filter(r => r.icp_status === 'rejected').length,
    unprocessed: rows.filter(r => r.icp_status === 'unprocessed').length,
  }

  const bySource: Record<string, number> = {}
  rows.forEach(r => {
    const s = r.scrape_source || 'unknown'
    bySource[s] = (bySource[s] || 0) + 1
  })

  return NextResponse.json({
    icpStats: [
      { tier: 'H1', label: 'ICP Passed', deals: byStatus.passed, pipeline: 0, avgDeal: 0, winRate: 0 },
      { tier: 'H2', label: 'Rejected', deals: byStatus.rejected, pipeline: 0, avgDeal: 0, winRate: 0 },
      { tier: 'H3', label: 'Unprocessed', deals: byStatus.unprocessed, pipeline: 0, avgDeal: 0, winRate: 0 },
    ],
    totalPipeline: 0,
    totalDeals: rows.length,
    byStatus,
    bySource,
    weeklyPipeline: [],
    stageDistribution: [],
  })
}
