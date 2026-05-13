'use client'
import { useState } from 'react'
import Sidebar from '@/components/layout/Sidebar'

export default function WarRoomLayout({ children }: { children: React.ReactNode }) {
  const [collapsed, setCollapsed] = useState(false)

  return (
    <div className="flex h-screen overflow-hidden" style={{ background: '#0F0F14' }}>
      <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(!collapsed)} />
      <main
        className="flex-1 overflow-y-auto p-6"
        style={{ background: '#0F0F14' }}
      >
        {children}
      </main>
    </div>
  )
}
