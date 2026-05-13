'use client'
import { useState } from 'react'
import { Plus, Clock } from 'lucide-react'

type Task = { id: number; title: string; priority: string; assignee: string; due: string; linked: string; color: string }

const initialTasks: Record<string, Task[]> = {
  'To Do': [
    { id: 1, title: 'Review Q2 ICP segmentation report', priority: 'high', assignee: 'Alex M.', due: 'Today', linked: 'ICP Report', color: '#EF4444' },
    { id: 2, title: 'Update competitor tracking list', priority: 'medium', assignee: 'Jordan K.', due: 'Tomorrow', linked: 'Integration Hub', color: '#F59E0B' },
    { id: 3, title: 'Send follow-up to warm leads', priority: 'high', assignee: 'Alex M.', due: 'Today', linked: 'Outbound Sequence', color: '#EF4444' },
    { id: 4, title: 'Add new script for objection handling', priority: 'low', assignee: 'Sam T.', due: 'Next week', linked: 'Scripts Library', color: '#666' },
  ],
  'In Progress': [
    { id: 5, title: 'Scrape competitor Instagram profiles', priority: 'urgent', assignee: 'Jordan K.', due: 'Today', linked: 'Integration', color: '#A855F7' },
    { id: 6, title: 'Qualify 50 inbound leads from website', priority: 'high', assignee: 'Alex M.', due: 'Tomorrow', linked: 'Unprocessed', color: '#EF4444' },
  ],
  'Review': [
    { id: 7, title: 'Review A/B test results for email sequences', priority: 'medium', assignee: 'Sam T.', due: 'Overdue', linked: 'Sequences', color: '#F59E0B' },
    { id: 8, title: 'Audit LinkedIn outreach performance', priority: 'medium', assignee: 'Jordan K.', due: 'Friday', linked: 'Campaigns', color: '#F59E0B' },
  ],
  'Done': [
    { id: 9, title: 'Set up Apollo integration pipeline', priority: 'high', assignee: 'Alex M.', due: 'Yesterday', linked: 'Integration', color: '#10B981' },
    { id: 10, title: 'Create cold email template for H1 ICP', priority: 'medium', assignee: 'Sam T.', due: 'Yesterday', linked: 'Scripts', color: '#10B981' },
  ],
}

const priorityColors: Record<string, { bg: string; text: string; label: string; color: string }> = {
  urgent: { bg: 'rgba(168,85,247,0.15)', text: '#C084FC', label: 'Urgent', color: '#A855F7' },
  high:   { bg: 'rgba(239,68,68,0.15)',  text: '#EF4444', label: 'High',   color: '#EF4444' },
  medium: { bg: 'rgba(245,158,11,0.15)', text: '#F59E0B', label: 'Medium', color: '#F59E0B' },
  low:    { bg: 'rgba(255,255,255,0.08)',text: 'rgba(255,255,255,0.4)', label: 'Low', color: '#666' },
}

const columns = ['To Do', 'In Progress', 'Review', 'Done']
const colColors: Record<string, string> = { 'To Do': '#A855F7', 'In Progress': '#22D3EE', 'Review': '#F59E0B', 'Done': '#10B981' }
const avatarColors = ['#A855F7', '#22D3EE', '#10B981', '#F59E0B']

export default function TasksPage() {
  const [tasks, setTasks] = useState<Record<string, Task[]>>(initialTasks)
  const moveTask = (taskId: number, from: string, to: string) => {
    if (from === to) return
    const task = tasks[from].find(t => t.id === taskId)
    if (!task) return
    setTasks(prev => ({ ...prev, [from]: prev[from].filter(t => t.id !== taskId), [to]: [...prev[to], task] }))
  }

  return (
    <div>
      <div className="page-header">
        <div><h1 className="page-title">Task Board</h1><p className="page-subtitle">{Object.values(tasks).flat().length} total tasks</p></div>
        <div className="flex items-center gap-3">
          <select className="input-field w-40 text-sm"><option>All Assignees</option><option>Alex M.</option><option>Jordan K.</option><option>Sam T.</option></select>
          <button className="btn-primary flex items-center gap-2"><Plus className="w-4 h-4" />Add Task</button>
        </div>
      </div>
      <div className="grid grid-cols-4 gap-4">
        {columns.map(col => (
          <div key={col}>
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center gap-2">
                <div className="w-2.5 h-2.5 rounded-full" style={{ background: colColors[col] }} />
                <span className="text-sm font-semibold text-white/70">{col}</span>
                <span className="text-xs px-1.5 py-0.5 rounded-md font-semibold" style={{ background: `${colColors[col]}15`, color: colColors[col] }}>{tasks[col].length}</span>
              </div>
              {col === 'To Do' && <button className="btn-icon p-1"><Plus className="w-3.5 h-3.5" /></button>}
            </div>
            <div className="space-y-2">
              {tasks[col].map(task => {
                const pc = priorityColors[task.priority]
                const avatarColor = avatarColors[task.assignee.charCodeAt(0) % avatarColors.length]
                return (
                  <div key={task.id} className="card p-3 cursor-grab active:cursor-grabbing transition-all duration-150 hover:border-border-hover" style={{ borderLeft: `3px solid ${pc.color}` }}>
                    <p className="text-sm font-medium mb-3 leading-tight">{task.title}</p>
                    <p className="text-xs text-white/25 mb-3">{task.linked}</p>
                    <div className="flex items-center justify-between">
                      <span className="badge text-xs" style={{ background: pc.bg, color: pc.text }}>{pc.label}</span>
                      <div className="flex items-center gap-2">
                        <span className="flex items-center gap-1 text-xs" style={{ color: task.due === 'Overdue' ? '#EF4444' : 'rgba(255,255,255,0.3)' }}>
                          <Clock className="w-3 h-3" />{task.due}
                        </span>
                        <div className="w-5 h-5 rounded-full flex items-center justify-center text-xs font-bold text-white" style={{ background: avatarColor }} title={task.assignee}>{task.assignee.charAt(0)}</div>
                      </div>
                    </div>
                    <div className="flex gap-1 mt-2 pt-2 border-t border-border-subtle">
                      {columns.filter(c => c !== col).map(targetCol => (
                        <button key={targetCol} onClick={() => moveTask(task.id, col, targetCol)} className="text-xs px-2 py-1 rounded transition-all duration-150 hover:bg-bg-hover" style={{ color: 'rgba(255,255,255,0.3)' }}>→ {targetCol}</button>
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}
