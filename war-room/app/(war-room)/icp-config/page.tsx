'use client'
import { useState, useEffect, useCallback } from 'react'
import {
  SlidersHorizontal,
  Check,
  Loader2,
  ChevronDown,
  ChevronRight,
  Save,
  AlertCircle,
  CheckCircle2,
  Target,
} from 'lucide-react'
import { createClient } from '@supabase/supabase-js'

const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
)

// ──────────────────────────────────────────────
// Toast System
// ──────────────────────────────────────────────
type ToastType = 'success' | 'error'

interface ToastItem {
  id: string
  message: string
  type: ToastType
}

function ToastContainer({ toasts }: { toasts: ToastItem[] }) {
  return (
    <div className="fixed bottom-6 right-6 z-50 flex flex-col gap-2 pointer-events-none">
      {toasts.map((t) => (
        <div
          key={t.id}
          className="flex items-center gap-3 px-4 py-3 rounded-xl text-sm font-medium shadow-lg pointer-events-auto"
          style={{
            background: t.type === 'success' ? 'rgba(16,185,129,0.12)' : 'rgba(239,68,68,0.12)',
            color: t.type === 'success' ? '#10B981' : '#EF4444',
            border: t.type === 'success' ? '1px solid rgba(16,185,129,0.3)' : '1px solid rgba(239,68,68,0.3)',
            backdropFilter: 'blur(12px)',
            animation: 'toastIn 0.3s ease-out',
          }}
        >
          {t.type === 'success' ? (
            <CheckCircle2 className="w-4 h-4 flex-shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 flex-shrink-0" />
          )}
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

// ──────────────────────────────────────────────
// Question Bank (hardcoded — matches quantrix_icp_configs columns)
// ──────────────────────────────────────────────
interface QuestionOption { value: string; label: string }

interface Question {
  id: string
  category_id: string
  type: 'multi_select' | 'range' | 'text' | 'exclude_list'
  required: boolean
  label: string
  description?: string
  options: QuestionOption[]
  preset_bands: string[]
}

interface Category { id: string; name: string }

const QUESTION_BANK = {
  version: '1.0',
  categories: [
    { id: 'industry', name: 'Industry Targeting' },
    { id: 'company', name: 'Company Size' },
    { id: 'funding', name: 'Funding Stage' },
    { id: 'geography', name: 'Geography' },
    { id: 'titles', name: 'Job Titles' },
  ] as Category[],
  questions: [
    // Industry Targeting
    {
      id: 'industries',
      category_id: 'industry',
      type: 'multi_select' as const,
      required: false,
      label: 'Target these industries',
      description: 'Select all industries that match your ICP.',
      options: [
        { value: 'SaaS/Tech', label: 'SaaS / Tech' },
        { value: 'E-commerce/Retail', label: 'E-commerce / Retail' },
        { value: 'Financial Services', label: 'Financial Services' },
        { value: 'Healthcare', label: 'Healthcare / MedTech' },
        { value: 'Marketing/Agency', label: 'Marketing / Agency' },
        { value: 'Consulting', label: 'Consulting' },
        { value: 'Real Estate', label: 'Real Estate' },
        { value: 'Education/EdTech', label: 'Education / EdTech' },
        { value: 'Manufacturing', label: 'Manufacturing' },
        { value: 'Logistics/Supply Chain', label: 'Logistics / Supply Chain' },
        { value: 'Media/Entertainment', label: 'Media / Entertainment' },
        { value: 'Professional Services', label: 'Professional Services' },
        { value: 'Other', label: 'Other' },
      ],
      preset_bands: [],
    },
    {
      id: 'exclude_industries',
      category_id: 'industry',
      type: 'exclude_list' as const,
      required: false,
      label: 'Exclude these industries',
      description: 'Prospects in these industries will be blocked.',
      options: [
        { value: 'Government', label: 'Government / Public Sector' },
        { value: 'Non-profit', label: 'Non-profit' },
        { value: 'Education-K12', label: 'K-12 Education' },
        { value: 'Legal', label: 'Legal Services' },
        { value: 'Construction', label: 'Construction' },
        { value: 'Hospitality', label: 'Hospitality' },
      ],
      preset_bands: [],
    },
    // Company Size
    {
      id: 'company_size_range',
      category_id: 'company',
      type: 'range' as const,
      required: false,
      label: 'Company size (employees)',
      preset_bands: [
        '1–10 (Bootstrapped / Solo)',
        '11–50 (Early Stage)',
        '51–200 (Growth)',
        '201–500 (Scale-up)',
        '501–1000 (Mid-market)',
        '1001–5000 (Enterprise)',
        '5000+ (Large Enterprise)',
      ],
      options: [],
    },
    // Funding Stage
    {
      id: 'funding_stages',
      category_id: 'funding',
      type: 'multi_select' as const,
      required: false,
      label: 'Funding stages to target',
      description: 'Select all funding stages that match your ICP.',
      options: [
        { value: 'Bootstrapped', label: 'Bootstrapped' },
        { value: 'Pre-seed', label: 'Pre-seed' },
        { value: 'Seed', label: 'Seed' },
        { value: 'Series A', label: 'Series A' },
        { value: 'Series B', label: 'Series B' },
        { value: 'Series C+', label: 'Series C and beyond' },
        { value: 'Public', label: 'Public / Listed' },
      ],
      preset_bands: [],
    },
    // Geography
    {
      id: 'countries',
      category_id: 'geography',
      type: 'multi_select' as const,
      required: false,
      label: 'Target these countries',
      description: 'Leave empty to target all countries.',
      options: [
        { value: 'US', label: 'United States' },
        { value: 'UK', label: 'United Kingdom' },
        { value: 'CA', label: 'Canada' },
        { value: 'AU', label: 'Australia' },
        { value: 'DE', label: 'Germany' },
        { value: 'FR', label: 'France' },
        { value: 'NL', label: 'Netherlands' },
        { value: 'SE', label: 'Sweden' },
        { value: 'NO', label: 'Norway' },
        { value: 'DK', label: 'Denmark' },
        { value: 'SG', label: 'Singapore' },
        { value: 'AE', label: 'UAE / Dubai' },
        { value: 'IN', label: 'India' },
        { value: 'BR', label: 'Brazil' },
        { value: 'Other', label: 'Other' },
      ],
      preset_bands: [],
    },
    {
      id: 'exclude_countries',
      category_id: 'geography',
      type: 'exclude_list' as const,
      required: false,
      label: 'Exclude these countries',
      description: 'Prospects from these countries will be blocked.',
      options: [
        { value: 'CN', label: 'China' },
        { value: 'RU', label: 'Russia' },
        { value: 'UA', label: 'Ukraine' },
      ],
      preset_bands: [],
    },
    // Job Titles
    {
      id: 'include_title_keywords',
      category_id: 'titles',
      type: 'text' as const,
      required: false,
      label: 'Include titles containing',
      description: 'Comma-separated keywords. Case-insensitive.',
      options: [],
      preset_bands: [],
    },
    {
      id: 'exclude_title_keywords',
      category_id: 'titles',
      type: 'text' as const,
      required: false,
      label: 'Exclude titles containing',
      description: 'Comma-separated blocked keywords. Case-insensitive.',
      options: [],
      preset_bands: [],
    },
    {
      id: 'exclude_companies',
      category_id: 'titles',
      type: 'text' as const,
      required: false,
      label: 'Exclude specific companies',
      description: 'Comma-separated company names to exclude.',
      options: [],
      preset_bands: [],
    },
  ] as Question[],
}

// Answer types
type MultiSelectAnswer = { selected: string[] }
type ExcludeListAnswer = { exclude: string[] }
type RangeAnswer = { preset?: string; min?: number; max?: number }
type TextAnswer = { keywords: string[] }
type Answer = MultiSelectAnswer | ExcludeListAnswer | RangeAnswer | TextAnswer
type Responses = Record<string, Answer>

// ──────────────────────────────────────────────
// Skeleton
// ──────────────────────────────────────────────
function PageSkeleton() {
  return (
    <div className="space-y-6">
      <div className="flex items-center gap-4 mb-2">
        <div className="w-10 h-10 rounded-xl bg-white/5 animate-pulse" />
        <div className="space-y-2">
          <div className="w-24 h-5 rounded bg-white/5 animate-pulse" />
          <div className="w-72 h-3 rounded bg-white/5 animate-pulse" />
        </div>
      </div>
      {[1, 2, 3].map((i) => (
        <div key={i} className="rounded-xl overflow-hidden animate-pulse" style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)' }}>
          <div className="px-5 py-4 border-b border-white/5">
            <div className="w-40 h-4 rounded bg-white/5" />
          </div>
          <div className="p-5 space-y-4">
            <div className="w-64 h-3 rounded bg-white/5" />
            <div className="space-y-2">
              {[1, 2, 3].map((j) => (
                <div key={j} className="flex items-center gap-2">
                  <div className="w-4 h-4 rounded bg-white/5" />
                  <div className="w-32 h-3 rounded bg-white/5" />
                </div>
              ))}
            </div>
          </div>
        </div>
      ))}
    </div>
  )
}

// ──────────────────────────────────────────────
// Custom Checkbox
// ──────────────────────────────────────────────
function Checkbox({
  checked,
  onChange,
  label,
}: {
  checked: boolean
  onChange: (v: boolean) => void
  label: string
}) {
  return (
    <label className="flex items-center gap-2.5 cursor-pointer group select-none">
      <div
        className="w-4 h-4 rounded flex items-center justify-center transition-all duration-150 shrink-0"
        style={{
          background: checked ? '#A855F7' : 'rgba(255,255,255,0.08)',
          border: checked ? '1px solid #A855F7' : '1px solid rgba(255,255,255,0.15)',
        }}
        onClick={(e) => { e.preventDefault(); onChange(!checked) }}
      >
        {checked && <Check className="w-2.5 h-2.5 text-white" strokeWidth={3} />}
      </div>
      <span
        className="text-sm leading-snug transition-colors"
        style={{ color: checked ? 'rgba(255,255,255,0.9)' : 'rgba(255,255,255,0.55)' }}
        onClick={(e) => { e.preventDefault(); onChange(!checked) }}
      >
        {label}
      </span>
    </label>
  )
}

// ──────────────────────────────────────────────
// Custom Radio Button
// ──────────────────────────────────────────────
function RadioButton({
  checked,
  onChange,
  label,
}: {
  checked: boolean
  onChange: () => void
  label: string
}) {
  return (
    <label className="flex items-center gap-3 cursor-pointer group select-none">
      <div
        className="w-4 h-4 rounded-full flex items-center justify-center transition-all duration-150 shrink-0"
        style={{
          background: checked ? '#A855F7' : 'transparent',
          border: checked ? '2px solid #A855F7' : '2px solid rgba(255,255,255,0.2)',
        }}
        onClick={(e) => { e.preventDefault(); onChange() }}
      >
        {checked && <div className="w-1.5 h-1.5 rounded-full bg-white" />}
      </div>
      <span
        className="text-sm leading-snug"
        style={{ color: checked ? 'rgba(255,255,255,0.9)' : 'rgba(255,255,255,0.55)' }}
        onClick={(e) => { e.preventDefault(); onChange() }}
      >
        {label}
      </span>
    </label>
  )
}

// ──────────────────────────────────────────────
// Category Section
// ──────────────────────────────────────────────
function CategorySection({
  category,
  questions,
  responses,
  onChange,
  defaultOpen = true,
}: {
  category: Category
  questions: Question[]
  responses: Responses
  onChange: (qId: string, answer: Answer) => void
  defaultOpen?: boolean
}) {
  const [open, setOpen] = useState(defaultOpen)
  const requiredCount = questions.filter((q) => q.required).length

  return (
    <div
      className="rounded-xl overflow-hidden transition-all duration-200"
      style={{ background: '#1A1A24', border: '1px solid rgba(255,255,255,0.06)' }}
    >
      <button
        onClick={() => setOpen((o) => !o)}
        className="w-full px-5 py-4 flex items-center justify-between hover:bg-white/[0.02] transition-colors"
      >
        <div className="flex items-center gap-3">
          <div className="w-7 h-7 rounded-lg flex items-center justify-center" style={{ background: 'rgba(168,85,247,0.12)' }}>
            <Target className="w-3.5 h-3.5" style={{ color: '#A855F7' }} />
          </div>
          <span className="text-sm font-semibold text-white">{category.name}</span>
          {requiredCount > 0 && (
            <span className="text-[10px] font-bold px-2 py-0.5 rounded-full"
              style={{ background: 'rgba(168,85,247,0.15)', color: '#A855F7' }}>
              {requiredCount} required
            </span>
          )}
        </div>
        {open ? (
          <ChevronDown className="w-4 h-4 text-white/30" />
        ) : (
          <ChevronRight className="w-4 h-4 text-white/30" />
        )}
      </button>

      {open && (
        <div style={{ borderTop: '1px solid rgba(255,255,255,0.05)' }}>
          <div className="p-5 space-y-8">
            {questions.map((question) => (
              <QuestionRenderer
                key={question.id}
                question={question}
                answer={responses[question.id]}
                onChange={(answer) => onChange(question.id, answer)}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  )
}

// ──────────────────────────────────────────────
// Question Renderer
// ──────────────────────────────────────────────
function QuestionRenderer({
  question,
  answer,
  onChange,
}: {
  question: Question
  answer: Answer | undefined
  onChange: (answer: Answer) => void
}) {
  if (question.type === 'multi_select' || question.type === 'exclude_list') {
    const selected = question.type === 'exclude_list'
      ? ((answer as ExcludeListAnswer)?.exclude ?? [])
      : ((answer as MultiSelectAnswer)?.selected ?? [])

    return (
      <div>
        <div className="flex items-start gap-2 mb-3">
          <span className="text-sm font-medium text-white leading-snug flex-shrink-0">
            {question.label}
          </span>
          {question.required && <span style={{ color: '#EF4444' }}>*</span>}
        </div>
        <div className="grid gap-2" style={{ gridTemplateColumns: 'repeat(auto-fill, minmax(200px, 1fr))' }}>
          {question.options.map((opt) => (
            <Checkbox
              key={opt.value}
              checked={selected.includes(opt.value)}
              onChange={(checked) => {
                const next = checked
                  ? [...selected, opt.value]
                  : selected.filter((v) => v !== opt.value)
                if (question.type === 'exclude_list') {
                  onChange({ exclude: next })
                } else {
                  onChange({ selected: next })
                }
              }}
              label={opt.label}
            />
          ))}
        </div>
        {question.description && (
          <p className="text-xs mt-2" style={{ color: 'rgba(255,255,255,0.3)' }}>
            {question.description}
          </p>
        )}
      </div>
    )
  }

  if (question.type === 'range') {
    const rangeAnswer = answer as RangeAnswer | undefined
    const [customMin, setCustomMin] = useState<number | ''>(rangeAnswer?.min ?? '')
    const [customMax, setCustomMax] = useState<number | ''>(rangeAnswer?.max ?? '')
    const [useCustom, setUseCustom] = useState(!rangeAnswer?.preset)

    return (
      <div>
        <div className="flex items-start gap-2 mb-3">
          <span className="text-sm font-medium text-white leading-snug flex-shrink-0">
            {question.label}
          </span>
          {question.required && <span style={{ color: '#EF4444' }}>*</span>}
        </div>

        {question.preset_bands.length > 0 && (
          <div className="space-y-2 mb-4">
            {question.preset_bands.map((band) => (
              <RadioButton
                key={band}
                checked={rangeAnswer?.preset === band}
                onChange={() => {
                  setUseCustom(false)
                  onChange({ preset: band })
                }}
                label={band}
              />
            ))}
            <RadioButton
              checked={useCustom}
              onChange={() => {
                setUseCustom(true)
                onChange({ min: customMin || undefined, max: customMax || undefined })
              }}
              label="Custom range"
            />
          </div>
        )}

        {useCustom && (
          <div className="flex items-center gap-4">
            <div className="flex-1">
              <label className="text-[11px] font-semibold text-white/40 uppercase tracking-wider block mb-1.5">Min</label>
              <input
                type="number"
                value={customMin}
                onChange={(e) => {
                  const v = e.target.value === '' ? '' : parseInt(e.target.value, 10)
                  setCustomMin(v)
                  if (v !== '') {
                    onChange({ min: v, max: customMax || undefined, preset: undefined })
                  }
                }}
                placeholder="e.g. 10"
                className="input-field"
                min={0}
              />
            </div>
            <div className="text-white/20 font-bold mt-5">—</div>
            <div className="flex-1">
              <label className="text-[11px] font-semibold text-white/40 uppercase tracking-wider block mb-1.5">Max</label>
              <input
                type="number"
                value={customMax}
                onChange={(e) => {
                  const v = e.target.value === '' ? '' : parseInt(e.target.value, 10)
                  setCustomMax(v)
                  if (v !== '') {
                    onChange({ min: customMin || undefined, max: v, preset: undefined })
                  }
                }}
                placeholder="e.g. 200"
                className="input-field"
                min={0}
              />
            </div>
            <div className="flex-1">
              <label className="text-[11px] font-semibold text-white/40 uppercase tracking-wider block mb-1.5">Or no limit</label>
              <button
                type="button"
                onClick={() => {
                  setCustomMin('')
                  setCustomMax('')
                  onChange({ min: undefined, max: undefined, preset: undefined })
                }}
                className="w-full px-3 py-2 rounded-lg text-xs font-medium transition-colors"
                style={{ background: 'rgba(255,255,255,0.05)', border: '1px solid rgba(255,255,255,0.08)', color: 'rgba(255,255,255,0.4)' }}
              >
                Clear
              </button>
            </div>
          </div>
        )}

        {question.description && (
          <p className="text-xs mt-3" style={{ color: 'rgba(255,255,255,0.3)' }}>
            {question.description}
          </p>
        )}
      </div>
    )
  }

  if (question.type === 'text') {
    const textAnswer = answer as TextAnswer | undefined
    const [inputValue, setInputValue] = useState(textAnswer?.keywords?.join(', ') ?? '')

    return (
      <div>
        <div className="flex items-start gap-2 mb-3">
          <span className="text-sm font-medium text-white leading-snug flex-shrink-0">
            {question.label}
          </span>
          {question.required && <span style={{ color: '#EF4444' }}>*</span>}
        </div>
        <input
          type="text"
          value={inputValue}
          onChange={(e) => {
            setInputValue(e.target.value)
            const keywords = e.target.value.split(',').map((k) => k.trim()).filter((k) => k.length > 0)
            onChange({ keywords })
          }}
          placeholder="Comma-separated (e.g. CEO, Founder, Head of)"
          className="input-field w-full"
        />
        <p className="text-[11px] mt-1.5" style={{ color: 'rgba(255,255,255,0.25)' }}>
          Separate values with commas. Case-insensitive matching.
        </p>
        {question.description && (
          <p className="text-xs mt-2" style={{ color: 'rgba(255,255,255,0.3)' }}>
            {question.description}
          </p>
        )}
      </div>
    )
  }

  return null
}

// ──────────────────────────────────────────────
// Validation
// ──────────────────────────────────────────────
function validateRequired(
  questions: Question[],
  responses: Responses
): { missing: string[] } {
  const missing = questions
    .filter((q) => q.required)
    .filter((q) => {
      const answer = responses[q.id]
      if (!answer) return true
      if (q.type === 'multi_select' || q.type === 'exclude_list') {
        const arr = q.type === 'exclude_list'
          ? (answer as ExcludeListAnswer).exclude ?? []
          : (answer as MultiSelectAnswer).selected ?? []
        return arr.length === 0
      }
      if (q.type === 'range') {
        const r = answer as RangeAnswer
        return !r.preset && r.min === undefined
      }
      if (q.type === 'text') {
        const t = answer as TextAnswer
        return !t.keywords || t.keywords.length === 0
      }
      return false
    })
    .map((q) => q.label)

  return { missing }
}

// ──────────────────────────────────────────────
// Supabase ↔ Question Bank mapping helpers
// ──────────────────────────────────────────────
function _split(val: string): string[] {
  return val ? val.split(',').map((v) => v.trim()).filter(Boolean) : []
}

function _join(arr: string[]): string {
  return arr.join(',')
}

function _parseRange(rawMin?: number, rawMax?: number): RangeAnswer {
  return { min: rawMin ?? undefined, max: rawMax ?? undefined }
}

function _parseCompanySizeRange(rawMin?: number, rawMax?: number): RangeAnswer {
  return _parseRange(rawMin, rawMax)
}

// Map Supabase row → question-bank Responses
function supabaseRowToResponses(row: Record<string, any>): Responses {
  return {
    industries: { selected: _split(row.industries ?? '') },
    exclude_industries: { exclude: _split(row.exclude_industries ?? '') },
    company_size_range: _parseCompanySizeRange(row.company_size_min, row.company_size_max),
    funding_stages: { selected: _split(row.funding_stages ?? '') },
    countries: { selected: _split(row.countries ?? '') },
    exclude_countries: { exclude: _split(row.exclude_countries ?? '') },
    include_title_keywords: { keywords: _split(row.include_title_keywords ?? '') },
    exclude_title_keywords: { keywords: _split(row.exclude_title_keywords ?? '') },
    exclude_companies: { keywords: _split(row.exclude_companies ?? '') },
  }
}

// Map Responses → Supabase row fields
function responsesToSupabase(fields: Responses): Record<string, any> {
  const f = fields
  return {
    industries: _join((f.industries as MultiSelectAnswer)?.selected ?? []),
    exclude_industries: _join((f.exclude_industries as ExcludeListAnswer)?.exclude ?? []),
    company_size_min: (f.company_size_range as RangeAnswer)?.min ?? 0,
    company_size_max: (f.company_size_range as RangeAnswer)?.max ?? 999999,
    funding_stages: _join((f.funding_stages as MultiSelectAnswer)?.selected ?? []),
    countries: _join((f.countries as MultiSelectAnswer)?.selected ?? []),
    exclude_countries: _join((f.exclude_countries as ExcludeListAnswer)?.exclude ?? []),
    include_title_keywords: _join((f.include_title_keywords as TextAnswer)?.keywords ?? []),
    exclude_title_keywords: _join((f.exclude_title_keywords as TextAnswer)?.keywords ?? []),
    exclude_companies: _join((f.exclude_companies as TextAnswer)?.keywords ?? []),
    updated_at: new Date().toISOString(),
  }
}

// ──────────────────────────────────────────────
// Page
// ──────────────────────────────────────────────
export default function ICPConfigPage() {
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [responses, setResponses] = useState<Responses>({})
  const [saving, setSaving] = useState(false)
  const [toasts, setToasts] = useState<ToastItem[]>([])
  const [validationErrors, setValidationErrors] = useState<string[]>([])
  const [isDirty, setIsDirty] = useState(false)
  const [rowId, setRowId] = useState<number | null>(null)

  const questionBank = QUESTION_BANK

  const addToast = useCallback((message: string, type: ToastType) => {
    const id = Math.random().toString(36).slice(2)
    setToasts((prev) => [...prev, { id, message, type }])
    setTimeout(() => setToasts((prev) => prev.filter((t) => t.id !== id)), 3500)
  }, [])

  const fetchConfig = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const { data, error: sbErr } = await supabase
        .from('quantrix_icp_configs')
        .select('*')
        .order('id', { ascending: true })
        .limit(1)
        .single()

      if (sbErr) throw new Error(sbErr.message)

      if (data) {
        setRowId(data.id)
        setResponses(supabaseRowToResponses(data))
      }
    } catch (e: any) {
      setError(e.message || 'Failed to load ICP configuration from Supabase')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchConfig() }, [fetchConfig])

  const handleAnswerChange = useCallback((qId: string, answer: Answer) => {
    setResponses((prev) => ({ ...prev, [qId]: answer }))
    setIsDirty(true)
    setValidationErrors((prev) => prev.filter((e) => !e.includes(qId)))
  }, [])

  const handleSave = async () => {
    if (!rowId) return

    const { missing } = validateRequired(questionBank.questions, responses)
    if (missing.length > 0) {
      setValidationErrors(missing)
      addToast(`Please answer all required questions (${missing.length} missing)`, 'error')
      return
    }

    setSaving(true)
    setValidationErrors([])
    try {
      const fields = responsesToSupabase(responses)
      const { error: sbErr } = await supabase
        .from('quantrix_icp_configs')
        .update(fields)
        .eq('id', rowId)

      if (sbErr) throw new Error(sbErr.message)

      setIsDirty(false)
      addToast('ICP configuration saved successfully', 'success')
    } catch (e: any) {
      addToast(e.message || 'Failed to save configuration', 'error')
    } finally {
      setSaving(false)
    }
  }

  const totalQuestions = questionBank.questions.length
  const answeredCount = Object.keys(responses).filter((k) => {
    const a = responses[k]
    if (!a) return false
    if ('selected' in a) return (a as MultiSelectAnswer).selected.length > 0
    if ('exclude' in a) return (a as ExcludeListAnswer).exclude.length > 0
    if ('keywords' in a) return (a as TextAnswer).keywords.length > 0
    if ('preset' in a || 'min' in a) return !!(a as RangeAnswer).preset || (a as RangeAnswer).min !== undefined
    return false
  }).length

  if (loading) {
    return (
      <div>
        <div className="page-header mb-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center"
              style={{ background: 'rgba(168,85,247,0.15)', border: '1px solid rgba(168,85,247,0.2)' }}>
              <SlidersHorizontal className="w-5 h-5" style={{ color: '#A855F7' }} />
            </div>
            <div>
              <div className="w-24 h-5 rounded bg-white/5 animate-pulse" />
              <div className="w-72 h-3 rounded bg-white/5 animate-pulse mt-1.5" />
            </div>
          </div>
        </div>
        <PageSkeleton />
      </div>
    )
  }

  if (error) {
    return (
      <div>
        <div className="page-header mb-6">
          <div className="flex items-center gap-3">
            <div className="w-10 h-10 rounded-xl flex items-center justify-center"
              style={{ background: 'rgba(168,85,247,0.15)', border: '1px solid rgba(168,85,247,0.2)' }}>
              <SlidersHorizontal className="w-5 h-5" style={{ color: '#A855F7' }} />
            </div>
            <div>
              <h1 className="page-title">ICP Config</h1>
              <p className="page-subtitle">Define your ideal customer profile</p>
            </div>
          </div>
        </div>
        <div
          className="px-5 py-4 rounded-xl flex items-start gap-3"
          style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.2)' }}
        >
          <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" style={{ color: '#F87171' }} />
          <div>
            <p className="text-sm font-medium" style={{ color: '#F87171' }}>{error}</p>
            <p className="text-xs mt-1" style={{ color: 'rgba(255,255,255,0.3)' }}>
              Make sure Supabase is connected and the ICP config table exists.
            </p>
            <button
              onClick={fetchConfig}
              className="mt-3 px-4 py-1.5 rounded-lg text-xs font-medium transition-colors"
              style={{ background: 'rgba(168,85,247,0.15)', color: '#C084FC', border: '1px solid rgba(168,85,247,0.25)' }}
            >
              Retry
            </button>
          </div>
        </div>
      </div>
    )
  }

  const grouped = questionBank.categories.map((cat) => ({
    category: cat,
    questions: questionBank.questions.filter((q) => q.category_id === cat.id),
  })).filter((g) => g.questions.length > 0)

  return (
    <div>
      {/* Header */}
      <div className="page-header mb-6">
        <div className="flex items-center justify-between gap-4 flex-wrap">
          <div className="flex items-center gap-3">
            <div
              className="w-10 h-10 rounded-xl flex items-center justify-center"
              style={{ background: 'rgba(168,85,247,0.15)', border: '1px solid rgba(168,85,247,0.2)' }}
            >
              <SlidersHorizontal className="w-5 h-5" style={{ color: '#A855F7' }} />
            </div>
            <div>
              <h1 className="page-title">ICP Config</h1>
              <p className="page-subtitle">
                Define your ideal customer profile — prospects will be filtered against these rules
              </p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="text-right hidden sm:block">
              <p className="text-xs font-medium" style={{ color: 'rgba(255,255,255,0.4)' }}>
                {answeredCount} / {totalQuestions} answered
              </p>
              <div className="mt-1 w-24 h-1 rounded-full overflow-hidden" style={{ background: 'rgba(255,255,255,0.08)' }}>
                <div
                  className="h-full rounded-full transition-all duration-300"
                  style={{
                    width: `${totalQuestions > 0 ? (answeredCount / totalQuestions) * 100 : 0}%`,
                    background: '#A855F7',
                  }}
                />
              </div>
            </div>

            {validationErrors.length > 0 && (
              <div
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium"
                style={{ background: 'rgba(239,68,68,0.12)', color: '#F87171', border: '1px solid rgba(239,68,68,0.2)' }}
              >
                <AlertCircle className="w-3 h-3" />
                {validationErrors.length} required
              </div>
            )}

            <button
              onClick={handleSave}
              disabled={saving || (!isDirty && validationErrors.length === 0)}
              className="flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold transition-all duration-150 disabled:opacity-40 disabled:cursor-not-allowed"
              style={{
                background: isDirty && !saving ? 'rgba(168,85,247,0.2)' : 'rgba(168,85,247,0.1)',
                color: '#C084FC',
                border: '1px solid rgba(168,85,247,0.3)',
              }}
            >
              {saving ? (
                <><Loader2 className="w-4 h-4 animate-spin" />Saving...</>
              ) : (
                <><Save className="w-4 h-4" />Save ICP</>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* Validation banner */}
      {validationErrors.length > 0 && (
        <div
          className="mb-6 px-4 py-3 rounded-xl"
          style={{ background: 'rgba(239,68,68,0.08)', border: '1px solid rgba(239,68,68,0.15)' }}
        >
          <div className="flex items-start gap-2">
            <AlertCircle className="w-4 h-4 mt-0.5 shrink-0 flex-shrink-0" style={{ color: '#F87171' }} />
            <div>
              <p className="text-xs font-semibold" style={{ color: '#F87171' }}>
                {validationErrors.length} required question{validationErrors.length > 1 ? 's' : ''} not answered
              </p>
              <ul className="mt-1 space-y-0.5">
                {validationErrors.slice(0, 5).map((err) => (
                  <li key={err} className="text-[11px]" style={{ color: 'rgba(255,255,255,0.4)' }}>
                    — {err}
                  </li>
                ))}
                {validationErrors.length > 5 && (
                  <li className="text-[11px]" style={{ color: 'rgba(255,255,255,0.3)' }}>
                    ...and {validationErrors.length - 5} more
                  </li>
                )}
              </ul>
            </div>
          </div>
        </div>
      )}

      {/* Categories */}
      <div className="space-y-4 pb-8">
        {grouped.map(({ category, questions }) => (
          <CategorySection
            key={category.id}
            category={category}
            questions={questions}
            responses={responses}
            onChange={handleAnswerChange}
            defaultOpen={true}
          />
        ))}
      </div>

      {/* Bottom save bar */}
      <div
        className="fixed bottom-0 left-0 right-0 px-6 py-4 flex items-center justify-between"
        style={{
          background: 'rgba(10,10,16,0.92)',
          borderTop: '1px solid rgba(255,255,255,0.06)',
          backdropFilter: 'blur(16px)',
          zIndex: 40,
        }}
      >
        <div className="flex items-center gap-4">
          <p className="text-xs" style={{ color: 'rgba(255,255,255,0.3)' }}>
            {answeredCount} of {totalQuestions} questions answered
          </p>
          {isDirty && (
            <span className="text-[10px] font-medium px-2 py-0.5 rounded-full"
              style={{ background: 'rgba(168,85,247,0.15)', color: '#A855F7' }}>
              Unsaved changes
            </span>
          )}
        </div>
        <button
          onClick={handleSave}
          disabled={saving}
          className="flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-semibold transition-all duration-150 disabled:opacity-40"
          style={{
            background: isDirty && !saving ? '#A855F7' : 'rgba(168,85,247,0.15)',
            color: isDirty && !saving ? '#fff' : '#C084FC',
          }}
        >
          {saving ? (
            <><Loader2 className="w-4 h-4 animate-spin" />Saving...</>
          ) : (
            <><Save className="w-4 h-4" />Save Configuration</>
          )}
        </button>
      </div>

      <ToastContainer toasts={toasts} />
    </div>
  )
}
