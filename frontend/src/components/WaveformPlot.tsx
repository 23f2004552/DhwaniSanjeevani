'use client'

import { useEffect, useRef, useState } from 'react'
import { getWaveform } from '@/lib/api'
import { Recording } from '@/types'

interface WaveformPlotProps {
  recording: Recording
  playheadPct?: number
  showSaliency?: boolean
}

const S1_COLOR  = 'rgba(0,180,216,0.85)'
const S2_COLOR  = 'rgba(16,185,129,0.85)'
const WAVE_COLOR = '#00b4d8'

export default function WaveformPlot({ recording, playheadPct = 0, showSaliency = false }: WaveformPlotProps) {
  const canvasRef   = useRef<HTMLCanvasElement>(null)
  const [data, setData]     = useState<{ times: number[]; amplitudes: number[] } | null>(null)
  const [loading, setLoading] = useState(true)

  // Pan/zoom state
  const [viewStart, setViewStart] = useState(0)
  const [viewEnd,   setViewEnd]   = useState(1)   // fraction of total samples
  const dragRef = useRef<{ x: number; vs: number; ve: number } | null>(null)

  useEffect(() => {
    getWaveform(recording.id, 4)
      .then(d => { setData(d); setLoading(false) })
      .catch(() => setLoading(false))
  }, [recording.id])

  useEffect(() => {
    if (!data || !canvasRef.current) return
    draw()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [data, viewStart, viewEnd, showSaliency, playheadPct])

  function draw() {
    const canvas = canvasRef.current!
    const ctx    = canvas.getContext('2d')!
    const W = canvas.width, H = canvas.height

    ctx.clearRect(0, 0, W, H)

    // Background
    ctx.fillStyle = '#0d1117'
    ctx.fillRect(0, 0, W, H)

    // Grid
    ctx.strokeStyle = 'rgba(48,54,61,0.6)'
    ctx.lineWidth = 0.5
    for (let i = 1; i < 10; i++) {
      const x = (W * i) / 10
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke()
    }
    for (let i = 1; i < 6; i++) {
      const y = (H * i) / 6
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke()
    }

    // Zero line
    ctx.strokeStyle = 'rgba(139,148,158,0.25)'
    ctx.lineWidth = 1
    ctx.beginPath(); ctx.moveTo(0, H / 2); ctx.lineTo(W, H / 2); ctx.stroke()

    const amps  = data!.amplitudes
    const times = data!.times
    const n     = amps.length
    const start = Math.floor(viewStart * n)
    const end   = Math.ceil(viewEnd * n)

    // ── Saliency heatmap ────────────────────────────────────────────────────
    if (showSaliency && recording.ai_saliency.length > 0) {
      const sal = recording.ai_saliency
      const salStep = sal.length / (end - start)
      for (let i = start; i < end - 1; i++) {
        const xi = ((i - start) / (end - start)) * W
        const xn = ((i - start + 1) / (end - start)) * W
        const si  = Math.min(Math.floor((i - start) * salStep), sal.length - 1)
        const alpha = sal[si] * 0.35
        ctx.fillStyle = `rgba(244,63,94,${alpha})`
        ctx.fillRect(xi, 0, xn - xi, H)
      }
    }

    // ── Waveform ─────────────────────────────────────────────────────────────
    const gradient = ctx.createLinearGradient(0, 0, 0, H)
    gradient.addColorStop(0,   'rgba(0,180,216,0.6)')
    gradient.addColorStop(0.5, 'rgba(0,180,216,1)')
    gradient.addColorStop(1,   'rgba(0,180,216,0.6)')

    ctx.strokeStyle = gradient
    ctx.lineWidth   = 1.2
    ctx.lineJoin    = 'round'
    ctx.beginPath()

    for (let i = start; i < end; i++) {
      const x = ((i - start) / (end - start)) * W
      const y = H / 2 - (amps[i] / 1) * (H / 2 - 8)
      if (i === start) ctx.moveTo(x, y)
      else             ctx.lineTo(x, y)
    }
    ctx.stroke()

    // ── S1 peaks (cyan dots) ─────────────────────────────────────────────────
    const downsample = 4
    recording.s1_peaks.forEach(pk => {
      const pkDown = Math.floor(pk / downsample)
      if (pkDown < start || pkDown >= end) return
      const x = ((pkDown - start) / (end - start)) * W
      const y = H / 2 - (amps[pkDown] ?? 0) * (H / 2 - 8)
      ctx.beginPath()
      ctx.arc(x, y, 5, 0, Math.PI * 2)
      ctx.fillStyle = S1_COLOR
      ctx.fill()
      ctx.strokeStyle = 'white'
      ctx.lineWidth   = 1
      ctx.stroke()
      ctx.fillStyle = 'white'
      ctx.font      = 'bold 9px Inter'
      ctx.fillText('S1', x + 7, y - 4)
    })

    // ── S2 peaks (green dots) ─────────────────────────────────────────────────
    recording.s2_peaks.forEach(pk => {
      const pkDown = Math.floor(pk / downsample)
      if (pkDown < start || pkDown >= end) return
      const x = ((pkDown - start) / (end - start)) * W
      const y = H / 2 - (amps[pkDown] ?? 0) * (H / 2 - 8)
      ctx.beginPath()
      ctx.arc(x, y, 4, 0, Math.PI * 2)
      ctx.fillStyle = S2_COLOR
      ctx.fill()
      ctx.strokeStyle = 'white'
      ctx.lineWidth   = 1
      ctx.stroke()
      ctx.fillStyle = 'white'
      ctx.font      = 'bold 9px Inter'
      ctx.fillText('S2', x + 7, y + 14)
    })

    // ── Playhead ──────────────────────────────────────────────────────────────
    if (playheadPct > 0) {
      const phFraction = (playheadPct / 100 - viewStart) / (viewEnd - viewStart)
      if (phFraction >= 0 && phFraction <= 1) {
        const px = phFraction * W
        ctx.strokeStyle = 'rgba(251,191,36,0.9)'
        ctx.lineWidth   = 1.5
        ctx.setLineDash([4, 4])
        ctx.beginPath(); ctx.moveTo(px, 0); ctx.lineTo(px, H); ctx.stroke()
        ctx.setLineDash([])
      }
    }

    // ── Axis labels ───────────────────────────────────────────────────────────
    if (times.length > 0) {
      ctx.fillStyle = 'rgba(139,148,158,0.7)'
      ctx.font      = '9px JetBrains Mono'
      const tStart = times[start] || 0
      const tEnd   = times[Math.min(end - 1, times.length - 1)] || 0
      ctx.fillText(`${tStart.toFixed(1)}s`, 4, H - 4)
      const label = `${tEnd.toFixed(1)}s`
      ctx.fillText(label, W - label.length * 5.5, H - 4)
    }
  }

  // ── Zoom via scroll ───────────────────────────────────────────────────────
  const onWheel = (e: React.WheelEvent) => {
    e.preventDefault()
    const scale  = viewEnd - viewStart
    const center = viewStart + scale / 2
    const newScale = Math.max(0.05, Math.min(1, scale * (1 + e.deltaY * 0.001)))
    setViewStart(Math.max(0, center - newScale / 2))
    setViewEnd  (Math.min(1, center + newScale / 2))
  }

  // ── Pan via drag ──────────────────────────────────────────────────────────
  const onMouseDown = (e: React.MouseEvent) => {
    dragRef.current = { x: e.clientX, vs: viewStart, ve: viewEnd }
  }
  const onMouseMove = (e: React.MouseEvent) => {
    if (!dragRef.current || !canvasRef.current) return
    const W = canvasRef.current.width
    const dx = (e.clientX - dragRef.current.x) / W
    const span = dragRef.current.ve - dragRef.current.vs
    const vs = Math.max(0, Math.min(1 - span, dragRef.current.vs - dx))
    setViewStart(vs)
    setViewEnd  (vs + span)
  }
  const onMouseUp = () => { dragRef.current = null }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4 text-[10px] text-gray-500">
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-cyan-500 inline-block" /> S1
          </span>
          <span className="flex items-center gap-1.5">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 inline-block" /> S2
          </span>
          {showSaliency && (
            <span className="flex items-center gap-1.5">
              <span className="w-2.5 h-2.5 rounded bg-rose-500/50 inline-block" /> AI Attention
            </span>
          )}
        </div>
        <button
          onClick={() => { setViewStart(0); setViewEnd(1) }}
          className="text-[10px] text-gray-600 hover:text-cyan-400 transition-colors"
        >
          Reset zoom
        </button>
      </div>
      <div className="rounded-lg overflow-hidden border border-navy-600 relative">
        {loading && (
          <div className="absolute inset-0 flex items-center justify-center bg-navy-900/80 z-10">
            <div className="text-xs text-gray-500 animate-pulse">Loading waveform…</div>
          </div>
        )}
        <canvas
          ref={canvasRef}
          width={1200}
          height={160}
          className="waveform-canvas select-none"
          onWheel={onWheel}
          onMouseDown={onMouseDown}
          onMouseMove={onMouseMove}
          onMouseUp={onMouseUp}
          onMouseLeave={onMouseUp}
          title="Scroll to zoom · Drag to pan"
        />
      </div>
      <p className="text-[10px] text-gray-600 text-center">Scroll to zoom · Drag to pan</p>
    </div>
  )
}
