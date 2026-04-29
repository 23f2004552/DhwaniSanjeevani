'use client'

import { useEffect, useState, useCallback } from 'react'
import { listRecordings, sseUrl } from '@/lib/api'
import { Recording } from '@/types'
import RecordingsTable from '@/components/RecordingsTable'
import DropZone from '@/components/DropZone'
import RecordButton from '@/components/RecordButton'
import Link from 'next/link'
import { Activity, Stethoscope, RefreshCw, GitCompare, AlertTriangle, Mic } from 'lucide-react'

// ── Animated ECG header decoration ──────────────────────────────────────────
function ECGLine() {
  return (
    <svg viewBox="0 0 600 60" className="w-full h-10 opacity-30" fill="none" stroke="currentColor">
      <polyline
        className="text-cyan-500"
        strokeWidth="1.5"
        points="0,30 60,30 80,30 90,5 100,55 110,30 130,30 200,30 220,30 230,8 240,52 250,30 270,30 340,30 360,30 370,10 380,50 390,30 410,30 480,30 500,30 510,12 520,48 530,30 550,30 600,30"
      />
    </svg>
  )
}

export default function HomePage() {
  const [recordings, setRecordings] = useState<Recording[]>([])
  const [loading, setLoading]       = useState(true)
  const [lastRefresh, setLastRefresh] = useState(new Date())
  const [compareIds, setCompareIds]   = useState<number[]>([])

  const refresh = useCallback(async () => {
    try {
      const data = await listRecordings()
      setRecordings(data)
      setLastRefresh(new Date())
    } catch (e) {
      console.error(e)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    refresh()
    // SSE for real-time updates
    const evtSource = new EventSource(sseUrl())
    evtSource.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.type === 'new_recording' || data.type === 'analysis_done') {
        refresh()
      }
    }
    // Polling fallback every 5s
    const interval = setInterval(refresh, 5000)
    return () => { evtSource.close(); clearInterval(interval) }
  }, [refresh])

  const totalNormal   = recordings.filter(r => r.ai_class?.toLowerCase() === 'normal').length
  const totalAbnormal = recordings.filter(r => r.ai_class && r.ai_class.toLowerCase() !== 'normal').length

  return (
    <main className="min-h-screen bg-navy-900 bg-grid-pattern bg-grid">
      {/* ── Top bar ─────────────────────────────────────────────────────────── */}
      <header className="border-b border-navy-700 bg-navy-900/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-xl animate-heartbeat inline-block">🫀</span>
            <div>
              <h1 className="text-sm font-bold text-white tracking-tight">Dhwani-Sanjeevani</h1>
              <p className="text-[10px] text-gray-600">AI Digital Stethoscope Dashboard</p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {compareIds.length === 2 && (
              <Link
                href={`/compare?a=${compareIds[0]}&b=${compareIds[1]}`}
                className="btn-primary flex items-center gap-1.5 text-xs"
              >
                <GitCompare size={12} /> Compare {compareIds.join(' vs ')}
              </Link>
            )}
            <button onClick={refresh} className="btn-ghost text-xs flex items-center gap-1.5">
              <RefreshCw size={12} /> Refresh
            </button>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-6 py-8 space-y-8 animate-fade-in">

        {/* ── Hero section ────────────────────────────────────────────────────── */}
        <div className="glass-card-glow p-8 relative overflow-hidden">
          <div className="absolute inset-0 bg-gradient-to-r from-cyan-500/5 to-purple-500/5 pointer-events-none" />
          <div className="flex flex-col md:flex-row items-start md:items-center gap-6">
            <div className="flex-1">
              <div className="flex items-center gap-2 mb-2">
                <Stethoscope size={20} className="text-cyan-400" />
                <span className="text-xs uppercase tracking-widest text-cyan-400 font-semibold">Clinical Dashboard</span>
              </div>
              <h2 className="text-2xl font-bold text-white mb-1">Recording Library</h2>
              
              <ECGLine />
            </div>
            <div className="flex gap-4">
              <div className="vital-card text-center min-w-[90px]">
                <div className="text-2xl font-bold text-white">{recordings.length}</div>
                <div className="text-[10px] text-gray-500 uppercase tracking-wider mt-1">Total</div>
              </div>
              {/* <div className="vital-card text-center min-w-[90px]">
                <div className="text-2xl font-bold text-emerald-400">{totalNormal}</div>
                <div className="text-[10px] text-gray-500 uppercase tracking-wider mt-1">Normal</div>
              </div>
              <div className="vital-card text-center min-w-[90px]">
                <div className="text-2xl font-bold text-rose-400">{totalAbnormal}</div>
                <div className="text-[10px] text-gray-500 uppercase tracking-wider mt-1">Abnormal</div>
              </div> */}
            </div>
          </div>
        </div>

        {/* ── Record + Upload row ──────────────────────────────────────────── */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">

          {/* Record from stethoscope */}
          <div className="glass-card p-6 border border-rose-500/20 relative overflow-hidden">
            <div className="absolute inset-0 bg-gradient-to-br from-rose-500/5 to-transparent pointer-events-none" />
            <h3 className="text-sm font-semibold text-white mb-1 flex items-center gap-2">
              <Mic size={14} className="text-rose-400" />
              Record from Stethoscope
            </h3>
            <p className="text-xs text-gray-500 mb-4">
              Plug in your stethoscope on <code className="text-rose-300 bg-navy-800 px-1 rounded">COM6</code> and hit record.
              DSP filters apply automatically.
            </p>
            <RecordButton onDone={() => setTimeout(refresh, 3000)} />
          </div>

          {/* Upload WAV */}
          <div className="glass-card p-6">
            <h3 className="text-sm font-semibold text-white mb-4 flex items-center gap-2">
              <Activity size={14} className="text-cyan-400" />
              Upload WAV File
            </h3>
            <DropZone onUploaded={() => setTimeout(refresh, 2000)} />
          </div>
        </div>

        {/* ── Recordings table ──────────────────────────────────────────────── */}
        <div className="glass-card overflow-hidden">
          <div className="px-6 py-4 border-b border-navy-700 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <div className="w-2 h-2 rounded-full bg-green-500 animate-pulse" />
              <span className="text-sm font-semibold text-white">Recordings</span>
              <span className="text-xs text-gray-500">· auto-refreshes every 5s</span>
            </div>
            <span className="text-[10px] text-gray-600">
              Last: {lastRefresh.toLocaleTimeString()}
            </span>
          </div>
          <RecordingsTable recordings={recordings} loading={loading} />
        </div>

      </div>
    </main>
  )
}
