import { NextRequest, NextResponse } from 'next/server'
import { createClient } from '@supabase/supabase-js'

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
const supabase = createClient(supabaseUrl, supabaseAnonKey)

// Default org for Speed Agency — in production this comes from auth
const DEFAULT_ORG_ID = '00000000-0000-0000-0000-000000000001'

export async function GET(request: NextRequest) {
  const { searchParams } = new URL(request.url)
  const orgId = searchParams.get('org_id') ?? DEFAULT_ORG_ID
  const tier = searchParams.get('tier')
  const stage = searchParams.get('stage')
  const contactStatus = searchParams.get('contact_status')

  let query = supabase
    .from('deals')
    .select('*, accounts(platform, handle), projects(name), orgs(name)')
    .eq('org_id', orgId)
    .order('created_at', { ascending: false })

  if (tier)           query = query.eq('icp_tier', tier)
  if (stage)          query = query.eq('stage', stage)
  if (contactStatus)  query = query.eq('contact_status', contactStatus)

  const { data, error } = await query

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json({ deals: data ?? [], count: data?.length ?? 0 })
}

export async function POST(request: NextRequest) {
  const body = await request.json()

  // Bulk insert — accepts an array of deals
  if (Array.isArray(body)) {
    const records = body.map(deal => ({
      org_id:           DEFAULT_ORG_ID,
      project_id:       deal.project_id ?? null,
      account_id:       deal.account_id ?? null,
      company_name:     deal.company_name,
      contact_name:     deal.contact_name ?? null,
      contact_email:    deal.contact_email ?? null,
      instagram_handle: deal.instagram_handle ?? null,
      domain:           deal.domain ?? null,
      deal_value_gbp:   deal.deal_value_gbp ?? 0,
      icp_tier:         deal.icp_tier ?? 'H3',
      stage:            deal.stage ?? 'New',
      desp_score:       deal.desp_score ?? 0,
      source:           deal.source ?? 'manual',
      contact_status:   deal.contact_status ?? 'processed',
    }))

    const { data, error } = await supabase
      .from('deals')
      .insert(records)
      .select()

    if (error) return NextResponse.json({ error: error.message }, { status: 500 })
    return NextResponse.json({ deals: data, count: data?.length ?? 0 })
  }

  // Single insert
  const { data, error } = await supabase
    .from('deals')
    .insert({
      org_id:              DEFAULT_ORG_ID,
      project_id:         body.project_id ?? null,
      account_id:          body.account_id ?? null,
      company_name:        body.company_name,
      contact_name:        body.contact_name ?? null,
      contact_email:       body.contact_email ?? null,
      instagram_handle:    body.instagram_handle ?? null,
      domain:             body.domain ?? null,
      deal_value_gbp:     body.deal_value_gbp ?? 0,
      icp_tier:           body.icp_tier ?? 'H3',
      stage:              body.stage ?? 'New',
      desp_score:         body.desp_score ?? 0,
      source:             body.source ?? 'manual',
      contact_status:     body.contact_status ?? 'unprocessed',
    })
    .select()
    .single()

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json({ deal: data })
}

export async function PATCH(request: NextRequest) {
  const body = await request.json()
  const { id, stage, deal_value_gbp, icp_tier, contact_name, contact_email, contact_status } = body

  if (!id) return NextResponse.json({ error: 'Missing deal id' }, { status: 400 })

  // Only update fields that exist in the Wizer deals table
  const updates: Record<string, unknown> = { updated_at: new Date().toISOString() }
  if (stage !== undefined)          updates.stage = stage
  if (deal_value_gbp !== undefined) updates.deal_value_gbp = deal_value_gbp
  if (icp_tier !== undefined)      updates.icp_tier = icp_tier
  if (contact_name !== undefined)   updates.contact_name = contact_name
  if (contact_email !== undefined)  updates.contact_email = contact_email
  if (contact_status !== undefined) updates.contact_status = contact_status

  const { data, error } = await supabase
    .from('deals')
    .update(updates)
    .eq('id', id)
    .select()
    .single()

  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json({ deal: data })
}

export async function DELETE(request: NextRequest) {
  const { searchParams } = new URL(request.url)
  const id = searchParams.get('id')
  const flush = searchParams.get('flush') === 'true'

  // Flush all deals for the org — use with caution
  if (flush) {
    const { error } = await supabase
      .from('deals')
      .delete()
      .eq('org_id', DEFAULT_ORG_ID)
    if (error) return NextResponse.json({ error: error.message }, { status: 500 })
    return NextResponse.json({ success: true, flushed: true })
  }

  if (!id) return NextResponse.json({ error: 'Missing deal id' }, { status: 400 })
  const { error } = await supabase.from('deals').delete().eq('id', id)
  if (error) return NextResponse.json({ error: error.message }, { status: 500 })
  return NextResponse.json({ success: true })
}
