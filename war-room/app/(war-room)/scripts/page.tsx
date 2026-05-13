'use client'
import { useState } from 'react'
import { Search, Plus, Eye, Edit3, Copy, MessageSquare, Phone, X, Mail } from 'lucide-react'

// Inline SVG icons for Reddit, Instagram, Facebook
const RedditIcon = ({ className }: { className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="currentColor">
    <path d="M12 0A12 12 0 0 0 0 12a12 12 0 0 0 12 12 12 12 0 0 0 12-12A12 12 0 0 0 12 0zm5.01 4.744c.688 0 1.25.561 1.25 1.249a1.25 1.25 0 0 1-2.498.056l-2.597-.547-.8 3.747c1.824.07 3.48.632 4.674 1.488.308-.309.73-.491 1.207-.491.968 0 1.754.786 1.754 1.754 0 .716-.435 1.333-1.01 1.614a3.111 3.111 0 0 1 .042.52c0 2.694-3.13 4.87-7.004 4.87-3.874 0-7.004-2.176-7.004-4.87 0-.183.015-.366.043-.534A1.748 1.748 0 0 1 4.028 12c0-.968.786-1.754 1.754-1.754.463 0 .898.196 1.207.49 1.207-.883 2.878-1.43 4.744-1.487l.885-4.182a.342.342 0 0 1 .14-.197.35.35 0 0 1 .238-.042l2.906.617a1.214 1.214 0 0 1 1.108-.701zM9.25 12C8.561 12 8 12.562 8 13.25c0 .687.561 1.248 1.25 1.248.687 0 1.248-.561 1.248-1.249 0-.688-.561-1.249-1.249-1.249zm5.5 0c-.687 0-1.248.561-1.248 1.25 0 .687.561 1.248 1.249 1.248.688 0 1.249-.561 1.249-1.249 0-.687-.562-1.249-1.25-1.249zm-5.466 3.99a.327.327 0 0 0-.231.094.33.33 0 0 0 0 .463c.842.842 2.484.913 2.961.913.477 0 2.105-.056 2.961-.913a.361.361 0 0 0 .029-.463.33.33 0 0 0-.464 0c-.547.533-1.684.73-2.512.73-.828 0-1.979-.196-2.512-.73a.326.326 0 0 0-.232-.095z"/>
  </svg>
)

const InstagramIcon = ({ className }: { className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="currentColor">
    <path d="M12 2.163c3.204 0 3.584.012 4.85.07 3.252.148 4.771 1.691 4.919 4.919.058 1.265.069 1.645.069 4.849 0 3.205-.012 3.584-.069 4.849-.149 3.225-1.664 4.771-4.919 4.919-1.266.058-1.644.07-4.85.07-3.204 0-3.584-.012-4.849-.07-3.26-.149-4.771-1.699-4.919-4.92-.058-1.265-.07-1.644-.07-4.849 0-3.204.013-3.583.07-4.849.149-3.227 1.664-4.771 4.919-4.919 1.266-.057 1.645-.069 4.849-.069zm0-2.163c-3.259 0-3.667.014-4.947.072-4.358.2-6.78 2.618-6.98 6.98-.059 1.281-.073 1.689-.073 4.948 0 3.259.014 3.668.072 4.948.2 4.358 2.618 6.78 6.98 6.98 1.281.058 1.689.072 4.948.072 3.259 0 3.668-.014 4.948-.072 4.354-.2 6.782-2.618 6.979-6.98.059-1.28.073-1.689.073-4.948 0-3.259-.014-3.667-.072-4.947-.196-4.354-2.617-6.78-6.979-6.98-1.281-.059-1.69-.073-4.949-.073zm0 5.838c-3.403 0-6.162 2.759-6.162 6.162s2.759 6.163 6.162 6.163 6.162-2.759 6.162-6.163c0-3.403-2.759-6.162-6.162-6.162zm0 10.162c-2.209 0-4-1.79-4-4 0-2.209 1.791-4 4-4s4 1.791 4 4c0 2.21-1.791 4-4 4zm6.406-11.845c-.796 0-1.441.645-1.441 1.44s.645 1.44 1.441 1.44c.795 0 1.439-.645 1.439-1.44s-.644-1.44-1.439-1.44z"/>
  </svg>
)

const FacebookIcon = ({ className }: { className?: string }) => (
  <svg className={className} viewBox="0 0 24 24" fill="currentColor">
    <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
  </svg>
)

const scripts = [
  {
    id: 1,
    name: 'Cold Email — SaaS Founders',
    category: 'Cold Email',
    description: 'Initial outreach email for SaaS founders. Focuses on pain points around growth and pipeline. A/B tested with 32% reply rate.',
    updated: '2d ago',
    color: '#A855F7',
    type: 'Email',
  },
  {
    id: 2,
    name: 'Follow-Up Sequence — Day 3',
    category: 'Follow Up',
    description: 'Third-day follow-up for non-responders. Low-pressure, value-add approach. Adds social proof and urgency.',
    updated: '1d ago',
    color: '#22D3EE',
    type: 'Email',
  },
  {
    id: 3,
    name: 'LinkedIn DM — Decision Maker',
    category: 'LinkedIn',
    description: 'First-touch LinkedIn DM for VPs and C-suite. Concise, 3-sentence max. No pitch, asks a question.',
    updated: '3d ago',
    color: '#3B82F6',
    type: 'DM',
  },
  {
    id: 4,
    name: 'Discovery Call — Opening Script',
    category: 'Discovery Call',
    description: 'Structured opening for discovery calls. 4 key questions to qualify ICP fit. Avoids pitching too early.',
    updated: '5d ago',
    color: '#10B981',
    type: 'Call',
  },
  {
    id: 5,
    name: 'Objection — Too Expensive',
    category: 'Objection Handling',
    description: 'Response to pricing objections. Focuses on ROI, not discounting. Reference case studies and ROI calculators.',
    updated: '1w ago',
    color: '#F59E0B',
    type: 'Call',
  },
  {
    id: 6,
    name: 'LinkedIn DM — Warm Introduction',
    category: 'LinkedIn',
    description: 'Follow-up LinkedIn DM after mutual connection or event. Leverages warm intro for credibility.',
    updated: '4d ago',
    color: '#3B82F6',
    type: 'DM',
  },
  {
    id: 7,
    name: 'Cold Call — Gatekeeper Script',
    category: 'Cold Call',
    description: 'Bypass the gatekeeper and get to the decision maker. Role-play tested with 67% success rate.',
    updated: '1w ago',
    color: '#10B981',
    type: 'Call',
  },
  {
    id: 8,
    name: 'Follow-Up — Meeting Booked',
    category: 'Follow Up',
    description: 'Post-meeting confirmation email with calendar invite, agenda prep, and social proof links.',
    updated: '2d ago',
    color: '#22D3EE',
    type: 'Email',
  },
  {
    id: 9,
    name: 'Re-engagement — Dormant Prospects',
    category: 'Cold Email',
    description: 'Last-chance re-engagement for cold leads. Uses milestone trigger ("Saw your company hit 100 users!")',
    updated: '3w ago',
    color: '#A855F7',
    type: 'Email',
  },
  {
    id: 10,
    name: 'Reddit — Comment Warm-Up',
    category: 'Reddit',
    description: 'Engage with relevant subreddit threads before DM. Comment with genuine value, build karma and familiarity, then softly DM.',
    updated: '1d ago',
    color: '#FF4500',
    type: 'Reddit',
  },
  {
    id: 11,
    name: 'Reddit — Post-to-DM Funnel',
    category: 'Reddit',
    description: 'Post a helpful answer in a relevant subreddit that draws DMs. Includes thread response + follow-up DM sequence for inbound interest.',
    updated: '3d ago',
    color: '#FF4500',
    type: 'Reddit',
  },
  {
    id: 12,
    name: 'Instagram DM — Cold Outreach',
    category: 'Instagram',
    description: 'Cold Instagram DM for prospects discovered via hashtag/competitor following. Short, specific hook referencing their content.',
    updated: '2d ago',
    color: '#E1306C',
    type: 'IG-DM',
  },
  {
    id: 13,
    name: 'Instagram DM — Engagement Warm-Up',
    category: 'Instagram',
    description: 'Warm-up sequence via story replies and post comments before sending a DM. Increases reply rate by 3x.',
    updated: '4d ago',
    color: '#E1306C',
    type: 'IG-DM',
  },
  {
    id: 14,
    name: 'Facebook DM — Group Member',
    category: 'Facebook',
    description: 'Facebook DM to prospects found in relevant Facebook Groups. Engages via group post comment first, then follows up via DM.',
    updated: '5d ago',
    color: '#1877F2',
    type: 'FB-DM',
  },
  {
    id: 15,
    name: 'Facebook DM — Event Attendee',
    category: 'Facebook',
    description: 'DM to people who attended the same Facebook event as your ICP. Uses event connection as the opener.',
    updated: '1w ago',
    color: '#1877F2',
    type: 'FB-DM',
  },
]

const categories = [
  'All', 'Cold Email', 'Follow Up', 'LinkedIn', 'Discovery Call',
  'Objection Handling', 'Cold Call', 'Reddit', 'Instagram', 'Facebook',
]

const typeIcons: Record<string, React.ReactNode> = {
  Email: <Mail className="w-3.5 h-3.5" />,
  DM: <MessageSquare className="w-3.5 h-3.5" />,
  Call: <Phone className="w-3.5 h-3.5" />,
  Reddit: <RedditIcon className="w-3.5 h-3.5" />,
  'IG-DM': <InstagramIcon className="w-3.5 h-3.5" />,
  'FB-DM': <FacebookIcon className="w-3.5 h-3.5" />,
}

const typeColors: Record<string, string> = {
  Email: '#A855F7',
  DM: '#22D3EE',
  Call: '#10B981',
  Reddit: '#FF4500',
  'IG-DM': '#E1306C',
  'FB-DM': '#1877F2',
}

// Content getters — returns plain strings without template literal brace issues
const getContent = (type: string): { subject?: string; body: string } => {
  // Map display type to content key
  const key = type === 'Email' ? 'Cold Email' : type
  if (key === 'Cold Email') return {
    subject: 'Quick question about [COMPANY]',
    body: [
      'Hi {{first_name}},',
      '',
      'Hope you\'re having a good week. I noticed [COMPANY] has been growing fast — congrats on the recent milestones.',
      '',
      'Most founders I talk to share the same challenge: their outbound team is generating leads but not filling the pipeline with qualified meetings.',
      '',
      'We help B2B SaaS companies like yours book 15-30 discovery calls per week with their ICP — using a combination of multi-channel outreach (email + LinkedIn + cold calling) and our own intelligence on decision-maker pain points.',
      '',
      'Worth a quick 15-minute call to see if there\'s a fit? Happy to share some case studies from similar companies.',
      '',
      'Best,',
      '{{sender_name}}',
    ].join('\n'),
  }
  if (type === 'DM') return {
    body: [
      'Hi {{first_name}} — saw your post about {{topic}} and it resonated. We help companies like {{company}} book more qualified meetings with their ICP.',
      '',
      'Worth a quick chat?',
    ].join('\n'),
  }
  if (type === 'Call') return {
    body: [
      '**Opening (30 sec)**',
      '"Hey {{first_name}}, thanks for taking the call. I\'ll keep this to 15 minutes — I know your time is valuable.',
      '',
      'Before I dive in, I want to make sure this is worth your while: are you currently using outbound prospecting to fill your pipeline, or is that something you\'re looking to improve?"',
      '',
      '**Discovery Questions:**',
      '1. "Walk me through your current outbound process — what\'s working and what\'s not?"',
      '2. "How many qualified meetings do you need per week to hit your revenue target?"',
      '3. "What\'s the biggest bottleneck right now — getting leads, converting them, or something else?"',
      '4. "If we could book you 20 qualified calls this month with your exact ICP, would that move the needle?"',
    ].join('\n'),
  }
  if (type === 'Reddit') return {
    body: [
      '**STEP 1 — Comment on the relevant thread (2-3 hours before DM):**',
      '',
      '"Your point about {{topic}} is exactly what we see with SaaS companies trying to scale outbound. Most teams we\'ve worked with hit a wall at 10-15 meetings/month because their prospecting is manual. Happy to share what\'s worked if useful."',
      '',
      '**STEP 2 — Send DM 2-3 hours after your comment is posted:**',
      '',
      '"Hey {{first_name}} — dropped a comment on your thread earlier. Figured this might be relevant: we help B2B SaaS companies book 15-25 qualified calls/month with their exact ICP using multi-channel outreach (email + Reddit + LinkedIn).',
      '',
      'Worth a quick 15-min call to see if there\'s a fit for what you\'re building? No pitch, just want to understand your outbound setup."',
      '',
      '**DM follow-up (if no reply after 3 days):**',
      '"Bumping this — did my last message come through? Would still love to share what we\'ve seen work for companies at {{company}}\'s stage."',
    ].join('\n'),
  }
  if (type === 'IG-DM') return {
    body: [
      '**STEP 1 — Warm engagement (do this for 3-5 days before DMing):**',
      '',
      '- Like 2-3 of their recent posts',
      '- Reply to their stories with a genuine comment',
      '- Save them to a Close Friends list in your Business Manager',
      '',
      '**STEP 2 — First DM (after warm engagement):**',
      '',
      '"hey {{first_name}}! been following your content for a bit — really resonates. especially your point about {{specific_post_topic}}. we\'re helping B2B companies like yours book more calls with their ICP using outbound. would love to share what we\'re seeing in the space. up for a quick chat?"',
      '',
      '**Follow-up DM (if no reply in 2 days):**',
      '"{{first_name}} — one more thing. we just published a case study on how a {{industry}} company went from 0 to 30 booked calls/month. might be relevant to what you\'re working on right now [link]"',
    ].join('\n'),
  }
  if (type === 'FB-DM') return {
    body: [
      '**STEP 1 — Group engagement (do this for 2-3 days before DMing):**',
      '',
      '- Comment on 2-3 of their posts in the relevant Facebook Group',
      '- Answer questions they ask in the group',
      '- Post your own helpful comment that adds genuine value',
      '',
      '**STEP 2 — First DM:**',
      '',
      '"Hi {{first_name}}! Loved your comment in the {{Group_Name}} group about {{topic}}. We\'re working with a lot of companies in the {{industry}} space who are trying to solve exactly that — specifically around booking more qualified calls with their ICP.',
      '',
      'Would you be open to a quick 15-minute chat? Happy to share what we\'re seeing work right now."',
    ].join('\n'),
  }
  return { body: '' }
}

export default function ScriptsPage() {
  const [search, setSearch] = useState('')
  const [activeCategory, setActiveCategory] = useState('All')
  const [selectedScript, setSelectedScript] = useState<typeof scripts[0] | null>(null)

  const filtered = scripts.filter(s =>
    (activeCategory === 'All' || s.category === activeCategory) &&
    (s.name.toLowerCase().includes(search.toLowerCase()) ||
     s.description.toLowerCase().includes(search.toLowerCase()))
  )

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Scripts Library</h1>
          <p className="page-subtitle">{scripts.length} scripts across {categories.length - 1} categories</p>
        </div>
        <button className="btn-primary flex items-center gap-2">
          <Plus className="w-4 h-4" />
          Create Script
        </button>
      </div>

      {/* Search + Category Filter */}
      <div className="flex items-center gap-3 mb-6">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-white/30" />
          <input
            className="input-field pl-9"
            placeholder="Search scripts..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="flex items-center gap-1 overflow-x-auto pb-1">
          {categories.map((cat) => (
            <button
              key={cat}
              onClick={() => setActiveCategory(cat)}
              className="px-3 py-1.5 rounded-lg text-xs font-medium whitespace-nowrap transition-all duration-150"
              style={{
                background: activeCategory === cat ? 'rgba(168,85,247,0.15)' : 'transparent',
                color: activeCategory === cat ? '#C084FC' : 'rgba(255,255,255,0.4)',
              }}
            >
              {cat}
            </button>
          ))}
        </div>
      </div>

      {/* Script Cards Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {filtered.map((script) => (
          <div
            key={script.id}
            className="card-hover p-5 cursor-pointer group"
            onClick={() => setSelectedScript(script)}
          >
            <div className="flex items-start justify-between mb-3">
              <div className="flex items-center gap-2">
                <div
                  className="w-8 h-8 rounded-lg flex items-center justify-center"
                  style={{ background: `${script.color}18` }}
                >
                  <span style={{ color: script.color }}>{typeIcons[script.type]}</span>
                </div>
                <span
                  className="badge text-xs"
                  style={{ background: `${script.color}18`, color: script.color }}
                >
                  {script.category}
                </span>
              </div>
              <span className="text-xs text-white/25">{script.updated}</span>
            </div>
            <h3 className="font-semibold text-sm mb-2">{script.name}</h3>
            <p className="text-xs text-white/40 leading-relaxed">{script.description}</p>
            <div className="flex items-center gap-2 mt-4 pt-3 border-t border-border-subtle">
              <button className="flex items-center gap-1.5 text-xs text-white/40 hover:text-accent-purple transition-colors">
                <Eye className="w-3.5 h-3.5" /> View
              </button>
              <button className="flex items-center gap-1.5 text-xs text-white/40 hover:text-white transition-colors">
                <Copy className="w-3.5 h-3.5" /> Duplicate
              </button>
              <button className="flex items-center gap-1.5 text-xs text-white/40 hover:text-white transition-colors">
                <Edit3 className="w-3.5 h-3.5" /> Edit
              </button>
            </div>
          </div>
        ))}
      </div>

      {filtered.length === 0 && (
        <div className="py-20 text-center text-white/30 text-sm">No scripts found matching your search</div>
      )}

      {/* Script Detail Modal */}
      {selectedScript && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center p-4"
          style={{ background: 'rgba(0,0,0,0.7)', backdropFilter: 'blur(4px)' }}
          onClick={() => setSelectedScript(null)}
        >
          <div
            className="card w-full max-w-2xl max-h-[80vh] overflow-hidden flex flex-col"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between p-5 border-b border-border-subtle">
              <div className="flex items-center gap-3">
                <div
                  className="w-9 h-9 rounded-lg flex items-center justify-center"
                  style={{ background: `${selectedScript.color}18` }}
                >
                  <span style={{ color: selectedScript.color }}>{typeIcons[selectedScript.type]}</span>
                </div>
                <div>
                  <h2 className="font-bold">{selectedScript.name}</h2>
                  <span
                    className="badge text-xs mt-0.5"
                    style={{ background: `${selectedScript.color}18`, color: selectedScript.color }}
                  >
                    {selectedScript.category}
                  </span>
                </div>
              </div>
              <button className="btn-icon" onClick={() => setSelectedScript(null)}>
                <X className="w-5 h-5" />
              </button>
            </div>

            <div className="flex-1 overflow-y-auto p-5">
              {selectedScript.type === 'Email' && (
                <div className="space-y-4">
                  <div>
                    <p className="text-xs text-white/40 mb-1.5 uppercase tracking-wider">Subject Line</p>
                    <div className="p-3 rounded-lg text-sm" style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)' }}>
                      {getContent(selectedScript.type).subject?.replace('{{first_name}}', selectedScript.name.split(' ')[0]).replace('[COMPANY]', selectedScript.name.split(' ')[0])}
                    </div>
                  </div>
                  <div>
                    <p className="text-xs text-white/40 mb-1.5 uppercase tracking-wider">Body</p>
                    <div
                      className="p-4 rounded-lg text-sm leading-relaxed whitespace-pre-wrap"
                      style={{ background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)', fontFamily: 'monospace' }}
                    >
                      {getContent(selectedScript.type).body}
                    </div>
                  </div>
                </div>
              )}

              {(selectedScript.type === 'DM' || selectedScript.type === 'Reddit' || selectedScript.type === 'IG-DM' || selectedScript.type === 'FB-DM') && (
                <div className="space-y-3">
                  {getContent(selectedScript.type).body.split('\n\n').map((section, i) => {
                    const isStep = /^\*\*STEP \d+/.test(section) || section.startsWith('**')
                    const isBullet = section.startsWith('- ')
                    return (
                      <div
                        key={i}
                        className="p-4 rounded-lg text-sm leading-relaxed whitespace-pre-wrap"
                        style={{
                          background: isStep ? `${selectedScript.color}10` : 'rgba(255,255,255,0.03)',
                          border: isStep ? `1px solid ${selectedScript.color}30` : '1px solid rgba(255,255,255,0.06)',
                          fontFamily: 'monospace',
                        }}
                      >
                        {section.replace(/\*\*/g, '')}
                      </div>
                    )
                  })}
                </div>
              )}

              {selectedScript.type === 'Call' && (
                <div className="space-y-3">
                  {getContent(selectedScript.type).body.split('\n\n').map((section, i) => {
                    const isHeader = section.startsWith('**')
                    return (
                      <div
                        key={i}
                        className="p-3 rounded-lg text-sm leading-relaxed whitespace-pre-wrap"
                        style={{
                          background: isHeader ? 'rgba(168,85,247,0.08)' : 'rgba(255,255,255,0.03)',
                          border: isHeader ? '1px solid rgba(168,85,247,0.15)' : '1px solid rgba(255,255,255,0.06)',
                          fontFamily: 'monospace',
                        }}
                      >
                        {section.replace(/\*\*/g, '')}
                      </div>
                    )
                  })}
                </div>
              )}
            </div>

            <div className="p-5 border-t border-border-subtle flex items-center justify-between">
              <p className="text-xs text-white/30">Last updated {selectedScript.updated}</p>
              <div className="flex items-center gap-2">
                <button className="btn-ghost flex items-center gap-2 text-sm">
                  <Copy className="w-4 h-4" />
                  Copy to Clipboard
                </button>
                <button className="btn-primary flex items-center gap-2 text-sm">
                  <Edit3 className="w-4 h-4" />
                  Edit Script
                </button>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
