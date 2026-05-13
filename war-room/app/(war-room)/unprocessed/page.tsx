'use client'
import { useState, useEffect } from 'react'
import { Search, MoreHorizontal, Archive, Edit3, UserPlus, RefreshCw } from 'lucide-react'
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

interface Prospect {
  id: string
  contact_name: string | null
  instagram_handle: string | null
  scrape_source: string | null
  updated_at: string | null
  [k: string]: unknown
}

export default function UnprocessedPage() {
  const [rows, setRows] = useState<Prospect[]>([])
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState<string[]>([])

  const fetchRows = async () => {
    setLoading(true)
    const { data } = await supabase
      .from('quantrix_prospects')
      .select('id, contact_name, instagram_handle, scrape_source, updated_at')
      .eq('icp_status', 'unprocessed')
      .order('updated_at', { ascending: false })
      .limit(200)
    setRows(data || [])
    setLoading(false)
  }

  useEffect(() => { fetchRows() }, [])

  const toggleAll = () => setSelected(selected.length === rows.length ? [] : rows.map((l) => l.id))

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Unprocessed Profiles</h1>
          <p className="page-subtitle">{loading ? 'Loading...' : `${rows.length} profiles awaiting enrichment`}</p>
        </div>
        <div className="flex items-center gap-3">
          <button onClick={fetchRows} className="btn-ghost flex items-center gap-2 text-sm" disabled={loading}>
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
            <input className="input-field pl-9 w-56" placeholder="Search..." />
          </div>
        </div>
      </div>
      <div className="flex-1" />
      <div className="card overflow-hidden">
        <table className="w-full">
          <thead>
            <tr className="border-b border-border-subtle">
              <th className="table-header table-cell w-10"><input type="checkbox" className="rounded" checked={selected.length === rows.length && rows.length > 0} onChange={toggleAll} /></th>
              <th className="table-header table-cell text-left">Contact</th>
              <th className="table-header table-cell text-left">Source</th>
              <th className="table-header table-cell text-left">Scraped At</th>
              <th className="table-header table-cell text-left">Status</th>
              <th className="table-header table-cell text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {loading ? (
              <tr><td colSpan={6} className="text-center py-12 text-white/30">Loading...</td></tr>
            ) : rows.length === 0 ? (
              <tr><td colSpan={6} className="py-16 text-center text-white/30 text-sm">No unprocessed profiles — run a scrape first</td></tr>
            ) : (
              rows.map((row) => (
                <tr key={row.id} className="table-row">
                  <td className="table-cell">
                    <input type="checkbox" className="rounded"
                      checked={selected.includes(row.id)}
                      onChange={() => setSelected(prev => prev.includes(row.id) ? prev.filter(id => id !== row.id) : [...prev, row.id])}
                    />
                  </td>
                  <td className="table-cell">
                    <div>
                      <p className="font-medium text-white">{row.contact_name || row.instagram_handle || '—'}</p>
                      <p className="text-xs text-white/40">{row.instagram_handle || ''}</p>
                    </div>
                  </td>
                  <td className="table-cell">
                    <span className="text-xs text-white/50">{((row.scrape_source) || '').replace('_', ' ').replace('instagram', 'IG').replace('linkedin', 'LI').toUpperCase()}</span>
                  </td>
                  <td className="table-cell">
                    <span className="text-xs text-white/40">{row.updated_at ? new Date(row.updated_at as string).toLocaleDateString() : '—'}</span>
                  </td>
                  <td className="table-cell">
                    <span className="badge-purple">Unprocessed</span>
                  </td>
                  <td className="table-cell text-right">
                    <div className="flex items-center justify-end gap-1">
                      <button className="btn-icon p-1.5"><UserPlus className="w-3.5 h-3.5" /></button>
                      <button className="btn-icon p-1.5"><Edit3 className="w-3.5 h-3.5" /></button>
                      <button className="btn-icon p-1.5"><Archive className="w-3.5 h-3.5" /></button>
                      <button className="btn-icon p-1.5"><MoreHorizontal className="w-3.5 h-3.5" /></button>
                    </div>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
        {!loading && <div className="mt-3 text-xs text-white/20 px-4 pb-3">{rows.length} profiles</div>}
      </div>
    </div>
  )
}
