import { createClient } from '@supabase/supabase-js'

const supabaseUrl = process.env.NEXT_PUBLIC_SUPABASE_URL!
const supabaseAnonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!

export const supabase = createClient(supabaseUrl, supabaseAnonKey)

export interface Deal {
  id: string
  company_name: string
  contact_name: string | null
  contact_email: string | null
  deal_value_gbp: number
  icp_tier: 'H1' | 'H2' | 'H3'
  stage: 'New' | 'Working' | 'Nurture' | 'Opportunity' | 'Negotiation' | 'Booked'
  desp_score: number
  source: string
  instagram_handle: string | null
  domain: string | null
  days_in_stage: number
  created_at: string
  updated_at: string
}

export interface ICPStats {
  tier: 'H1' | 'H2' | 'H3'
  label: string
  deals: number
  pipeline: number
  avgDeal: number
  winRate: number
}
