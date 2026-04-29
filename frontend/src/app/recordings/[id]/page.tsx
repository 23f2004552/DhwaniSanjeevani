'use client'

import { useEffect, useState } from 'react'
import { useParams, useRouter } from 'next/navigation'
import { getRecording, reanalyze, spectrogramUrl, reportUrl, sseUrl } from '@/lib/api'
import { Recording } from '@/types'
import WaveformPlot from '@/components/WaveformPlot'
import VitalsPanel from '@/components/VitalsPanel'
import AICard from '@/components/AICard'
import AudioPlayer from '@/components/AudioPlayer'
import {
  ArrowLeft, RefreshCw, Download, Loader2, Stethoscope, Activity,
  BarChart2, GitCompare, AlertTriangle
} from 'lucide-react'
import Link from 'next/link'
import Image from 'next/image'

export default function RecordingPage() {
  const { id } = useParams<{ id: string }>()
  const router  = useRouter()
  const recId   = parseInt(id)

  const [rec,         setRec]         = useState<Recording | null>(null)
  const [loading,     setLoading]     = useState(true)
  const [showSaliency, setShowSaliency] = useState(false)
  const [playheadPct,  setPlayheadPct]  = useState(0)
  const [tab,          setTab]          = useState<'waveform' | 'spectrogram' | 'pcg'>('waveform')
  const [patientName,  setPatientName]  = useState('')
  const [reanalyzing,  setReanalyzing]  = useState(false)

  const load = async () => {
    try {
      const data = await getRecording(recId)
      setRec(data)
      setLoading(false)
    } catch {
      setLoading(false)
    }
  }

  useEffect(() => {
    load()
    // SSE for live status updates
    const evtSource = new EventSource(sseUrl())
    evtSource.onmessage = (e) => {
      const data = JSON.parse(e.data)
      if (data.type === 'analysis_done' && data.id === recId) {
        load()
      }
    }
    // Poll while analysis is running
    const interval = setInterval(() => {
      if (rec?.analysis_status === 'running' || rec?.analysis_status === 'pending') {
        load()
      }
    }, 3000)
    return () => { evtSource.close(); clearInterval(interval) }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [recId])

  const handleReanalyze = async () => {
    setReanalyzing(true)
    await reanalyze(recId)
    await load()
    setReanalyzing(false)
  }

  if (loading) {
    return (
      <div className="min-h-screen bg-navy-900 flex items-center justify-center">
        <Loader2 size={24} className="text-cyan-400 animate-spin" />
      </div>
    )
  }

  if (!rec) {
    return (
      <div className="min-h-screen bg-navy-900 flex flex-col items-center justify-center gap-4">
        <p className="text-gray-400">Recording not found</p>
        <Link href="/" className="btn-ghost text-sm">← Back</Link>
      </div>
    )
  }

  return (
    <main className="min-h-screen bg-navy-900 bg-grid-pattern bg-grid">
      {/* ── Top bar ──────────────────────────────────────────────────────────── */}
      <header className="border-b border-navy-700 bg-navy-900/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Link href="/" className="text-gray-500 hover:text-cyan-400 transition-colors">
              <ArrowLeft size={18} />
            </Link>
            <Stethoscope size={16} className="text-cyan-400" />
            <span className="text-sm font-semibold text-white truncate max-w-xs">{rec.filename}</span>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href={`/compare?a=${recId}`}
              className="btn-ghost text-xs flex items-center gap-1"
            >
              <GitCompare size={12} /> Compare
            </Link>
            <button
              onClick={handleReanalyze}
              disabled={reanalyzing || rec.analysis_status === 'running'}
              className="btn-ghost text-xs flex items-center gap-1"
            >
              <RefreshCw size={12} className={reanalyzing ? 'animate-spin' : ''} />
              Re-analyze
            </button>
            <a
              href={reportUrl(recId, patientName)}
              download
              className="btn-primary text-xs flex items-center gap-1"
            >
              <Download size={12} /> PDF Report
            </a>
          </div>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-6 py-6 animate-fade-in">

        {/* ── Patient name input (for PDF) ─────────────────────────────────── */}
        <div className="mb-4 flex items-center gap-3">
          <input
            type="text"
            placeholder="Patient name (for PDF report)"
            value={patientName}
            onChange={(e) => setPatientName(e.target.value)}
            className="flex-1 max-w-xs px-3 py-1.5 rounded-lg bg-navy-800 border border-navy-600 text-sm text-gray-300 placeholder-gray-600 focus:outline-none focus:border-cyan-500/50 transition-colors"
          />
        </div>

        {/* ── Main grid ────────────────────────────────────────────────────── */}
        <div className="grid grid-cols-1 xl:grid-cols-[1fr_300px] gap-6">

          {/* ── Left column ─────────────────────────────────────────────────── */}
          <div className="space-y-6">

            {/* Tab bar */}
            <div className="flex gap-1 border-b border-navy-700 pb-0">
              {([
                { key: 'waveform',    label: 'Waveform',    icon: Activity  },
                { key: 'spectrogram', label: 'Spectrogram', icon: BarChart2 },
                { key: 'pcg',         label: 'PCG View',    icon: Stethoscope},
              ] as const).map(({ key, label, icon: Icon }) => (
                <button
                  key={key}
                  onClick={() => setTab(key)}
                  className={`flex items-center gap-1.5 px-4 py-2 text-xs font-medium border-b-2 transition-all -mb-px
                    ${tab === key
                      ? 'border-cyan-500 text-cyan-400'
                      : 'border-transparent text-gray-500 hover:text-gray-400'
                    }`}
                >
                  <Icon size={12} /> {label}
                </button>
              ))}
            </div>

            {/* ── Waveform tab ──────────────────────────────────────────────── */}
            {tab === 'waveform' && (
              <div className="glass-card p-5 space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-widest text-cyan-400 flex items-center gap-2">
                  <Activity size={12} /> Full Waveform
                </h3>
                <WaveformPlot
                  recording={rec}
                  playheadPct={playheadPct}
                  showSaliency={showSaliency}
                />
                {rec.analysis_status !== 'done' && (
                  <div className="flex items-center gap-2 text-xs text-amber-400 bg-amber-500/10 rounded px-3 py-2">
                    <Loader2 size={12} className="animate-spin" />
                    Analysis in progress — S1/S2 markers will appear when complete.
                  </div>
                )}
              </div>
            )}

            {/* ── Spectrogram tab ───────────────────────────────────────────── */}
            {tab === 'spectrogram' && (
              <div className="glass-card p-5 space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-widest text-cyan-400 flex items-center gap-2">
                  <BarChart2 size={12} /> Mel-Spectrogram (AI Input View)
                </h3>
                {rec.analysis_status === 'done' ? (
                  <div className="rounded-lg overflow-hidden border border-navy-600">
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={spectrogramUrl(recId)}
                      alt="Mel-spectrogram"
                      className="w-full"
                      loading="lazy"
                    />
                  </div>
                ) : (
                  <div className="h-48 flex items-center justify-center text-gray-600 text-sm">
                    <Loader2 size={16} className="animate-spin mr-2" />
                    Generating spectrogram…
                  </div>
                )}
                <p className="text-[10px] text-gray-600">
                  Mel-spectrogram ({25}–{500} Hz, {128} mel bands, 4096-pt FFT) — exactly what the AI classifier receives.
                </p>
              </div>
            )}

            {/* ── PCG View ──────────────────────────────────────────────────── */}
            {tab === 'pcg' && (
              <div className="glass-card p-5 space-y-3">
                <h3 className="text-xs font-semibold uppercase tracking-widest text-cyan-400 flex items-center gap-2">
                  <Stethoscope size={12} /> Phonocardiogram (PCG)
                </h3>
                <PCGView recording={rec} />
              </div>
            )}

            {/* ── Audio player ──────────────────────────────────────────────── */}
            <AudioPlayer recordingId={recId} sampleRate={rec.sample_rate ?? 2000} />
          </div>

          {/* ── Right sidebar ─────────────────────────────────────────────── */}
          <div className="space-y-4">
            <VitalsPanel recording={rec} />
            {/* <AICard
              recording={rec}
              showSaliency={showSaliency}
              onToggleSaliency={() => setShowSaliency(s => !s)}
            /> */}
          </div>
        </div>

      </div>
    </main>
  )
}

// ── PCG View (zoomed single cardiac cycle) ────────────────────────────────────
function PCGView({ recording: r }: { recording: Recording }) {
  return (
    <div className="space-y-4">
      {r.bpm && r.duration_s && r.s1_peaks.length >= 2 ? (
        <>
          <div className="grid grid-cols-3 gap-3 text-center">
            <div className="vital-card">
              <div className="text-xs text-gray-500 mb-1">Systole</div>
              <div className="text-lg font-mono font-bold text-amber-400">{r.systole_ms?.toFixed(0)} ms</div>
            </div>
            <div className="vital-card">
              <div className="text-xs text-gray-500 mb-1">Heart Rate</div>
              <div className="text-lg font-mono font-bold text-emerald-400">{Math.round(r.bpm)} BPM</div>
            </div>
            <div className="vital-card">
              <div className="text-xs text-gray-500 mb-1">Diastole</div>
              <div className="text-lg font-mono font-bold text-cyan-400">{r.diastole_ms?.toFixed(0)} ms</div>
            </div>
          </div>

          {/* Stylized cardiac cycle diagram */}
          <div className="rounded-xl bg-navy-900 border border-navy-700 p-4 relative overflow-hidden" style={{ height: 120 }}>
            <div className="absolute inset-0 flex items-center px-4">
              {/* Systole region */}
              <div
                className="bg-amber-500/15 border-l-2 border-r-2 border-amber-500/40 flex items-end justify-center pb-1"
                style={{ width: '35%', height: '80%', borderRadius: '0 8px 8px 0' }}
              >
                <span className="text-[9px] text-amber-400/70">SYSTOLE</span>
              </div>
              {/* Diastole region */}
              <div
                className="bg-cyan-500/10 border-l border-r border-cyan-500/30 flex items-end justify-center pb-1"
                style={{ width: '55%', height: '70%' }}
              >
                <span className="text-[9px] text-cyan-400/70">DIASTOLE</span>
              </div>
            </div>
            {/* S1/S2 labels */}
            <div className="absolute top-2 left-6 text-[10px] text-cyan-400 font-bold">S1</div>
            <div className="absolute top-2 text-[10px] text-emerald-400 font-bold" style={{ left: '38%' }}>S2</div>
            <div className="absolute top-2 right-6 text-[10px] text-cyan-400 font-bold">S1</div>
          </div>
          <p className="text-[10px] text-gray-600 text-center">
            Schematic view of one cardiac cycle based on detected S1/S2 intervals
          </p>
        </>
      ) : (
        <div className="text-center py-8 text-gray-600 text-sm">
          <Loader2 size={16} className="mx-auto animate-spin mb-2" />
          PCG view available after analysis completes
        </div>
      )}
    </div>
  )
}
