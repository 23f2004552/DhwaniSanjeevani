'use client'

import { useEffect, useRef, useState, useCallback } from 'react'
import { Play, Pause, SkipBack, SkipForward, Volume2, Repeat, Gauge } from 'lucide-react'
import { StethoscopeMode, STETHOSCOPE_MODES } from '@/types'
import { audioUrl } from '@/lib/api'

interface AudioPlayerProps {
  recordingId: number
  sampleRate?: number
}

const SPEEDS = [0.25, 0.5, 1, 2] as const
const GAIN_MIN = 0
const GAIN_MAX = 24

export default function AudioPlayer({ recordingId }: AudioPlayerProps) {
  const audioCtxRef     = useRef<AudioContext | null>(null)
  const sourceRef       = useRef<AudioBufferSourceNode | null>(null)
  const gainNodeRef     = useRef<GainNode | null>(null)
  const lowFilterRef    = useRef<BiquadFilterNode | null>(null)
  const highFilterRef   = useRef<BiquadFilterNode | null>(null)
  const bufferRef       = useRef<AudioBuffer | null>(null)
  const startTimeRef    = useRef(0)
  const pauseOffsetRef  = useRef(0)

  const [isPlaying, setIsPlaying]     = useState(false)
  const [isLooping,  setIsLooping]    = useState(false)
  const [mode,       setMode]         = useState<StethoscopeMode>('bell')
  const [speedIdx,   setSpeedIdx]     = useState(2)              // default 1x
  const [gainDb,     setGainDb]       = useState(0)
  const [progress,   setProgress]     = useState(0)              // 0-100
  const [duration,   setDuration]     = useState(0)
  const [currentTime, setCurrentTime] = useState(0)
  const [loading,    setLoading]      = useState(false)
  const [error,      setError]        = useState<string | null>(null)

  const raf = useRef<number | null>(null)

  // ── Load audio buffer ─────────────────────────────────────────────────────
  const loadBuffer = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const AudioContextClass = window.AudioContext || (window as any).webkitAudioContext
      const ctx = new AudioContextClass()
      audioCtxRef.current = ctx
      const res = await fetch(audioUrl(recordingId))
      if (!res.ok) throw new Error('Failed to fetch audio')
      const raw = await res.arrayBuffer()
      bufferRef.current = await ctx.decodeAudioData(raw)
      setDuration(bufferRef.current.duration)
    } catch (e: any) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [recordingId])

  useEffect(() => {
    loadBuffer()
    return () => {
      sourceRef.current?.stop()
      audioCtxRef.current?.close()
      if (raf.current) cancelAnimationFrame(raf.current)
    }
  }, [loadBuffer])

  // ── Keyboard shortcuts ────────────────────────────────────────────────────
  useEffect(() => {
    const handler = (e: KeyboardEvent) => {
      if (e.target instanceof HTMLInputElement || e.target instanceof HTMLTextAreaElement) return
      if (e.code === 'Space')  { e.preventDefault(); togglePlay() }
      if (e.code === 'ArrowLeft')  { e.preventDefault(); seekBy(-2) }
      if (e.code === 'ArrowRight') { e.preventDefault(); seekBy(2)  }
      if (e.key === '1') setMode('bell')
      if (e.key === '2') setMode('diaphragm')
      if (e.key === '3') setMode('extended')
    }
    window.addEventListener('keydown', handler)
    return () => window.removeEventListener('keydown', handler)
  })

  // ── Build and connect audio graph ─────────────────────────────────────────
  const buildGraph = useCallback((offset: number) => {
    const ctx = audioCtxRef.current
    const buffer = bufferRef.current
    if (!ctx || !buffer) return

    sourceRef.current?.stop()

    const modeConfig = STETHOSCOPE_MODES[mode]

    // Low-pass (high-cut)
    const high = ctx.createBiquadFilter()
    high.type = 'lowpass'
    high.frequency.value = modeConfig.highHz
    high.Q.value = 0.707

    // High-pass (low-cut)
    const low = ctx.createBiquadFilter()
    low.type = 'highpass'
    low.frequency.value = modeConfig.lowHz
    low.Q.value = 0.707

    // Gain
    const gain = ctx.createGain()
    gain.gain.value = Math.pow(10, gainDb / 20)

    const src = ctx.createBufferSource()
    src.buffer = buffer
    src.playbackRate.value = SPEEDS[speedIdx]
    src.loop = isLooping

    src.connect(low)
    low.connect(high)
    high.connect(gain)
    gain.connect(ctx.destination)

    gainNodeRef.current  = gain
    lowFilterRef.current  = low
    highFilterRef.current = high
    sourceRef.current    = src

    src.start(0, offset)
    startTimeRef.current = ctx.currentTime - offset / SPEEDS[speedIdx]
    setIsPlaying(true)

    src.onended = () => {
      if (!isLooping) {
        setIsPlaying(false)
        setProgress(0)
        setCurrentTime(0)
        pauseOffsetRef.current = 0
        if (raf.current) cancelAnimationFrame(raf.current)
      }
    }

    const tick = () => {
      if (!ctx || !buffer) return
      const elapsed = (ctx.currentTime - startTimeRef.current) * SPEEDS[speedIdx]
      const clamped = Math.min(elapsed, buffer.duration)
      setCurrentTime(clamped)
      setProgress((clamped / buffer.duration) * 100)
      raf.current = requestAnimationFrame(tick)
    }
    raf.current = requestAnimationFrame(tick)
  }, [mode, gainDb, speedIdx, isLooping])

  const togglePlay = useCallback(() => {
    if (!bufferRef.current || !audioCtxRef.current) return
    if (audioCtxRef.current.state === 'suspended') audioCtxRef.current.resume()

    if (isPlaying) {
      // Pause
      const ctx = audioCtxRef.current
      pauseOffsetRef.current = (ctx.currentTime - startTimeRef.current) * SPEEDS[speedIdx]
      sourceRef.current?.stop()
      setIsPlaying(false)
      if (raf.current) cancelAnimationFrame(raf.current)
    } else {
      buildGraph(pauseOffsetRef.current)
    }
  }, [isPlaying, speedIdx, buildGraph])

  const seekBy = useCallback((seconds: number) => {
    const was = isPlaying
    if (was) {
      const ctx = audioCtxRef.current!
      pauseOffsetRef.current = Math.max(0, Math.min(
        (ctx.currentTime - startTimeRef.current) * SPEEDS[speedIdx] + seconds,
        duration
      ))
      sourceRef.current?.stop()
      if (raf.current) cancelAnimationFrame(raf.current)
    } else {
      pauseOffsetRef.current = Math.max(0, Math.min(pauseOffsetRef.current + seconds, duration))
    }
    if (was) buildGraph(pauseOffsetRef.current)
  }, [isPlaying, speedIdx, duration, buildGraph])

  // Re-build graph when mode/gain/speed changes while playing
  useEffect(() => {
    if (isPlaying) {
      const ctx = audioCtxRef.current!
      pauseOffsetRef.current = (ctx.currentTime - startTimeRef.current) * SPEEDS[speedIdx]
      sourceRef.current?.stop()
      if (raf.current) cancelAnimationFrame(raf.current)
      buildGraph(pauseOffsetRef.current)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mode, gainDb, speedIdx, isLooping])

  const fmt = (s: number) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, '0')}`
  const speed = SPEEDS[speedIdx]

  return (
    <div className="glass-card p-5 space-y-4 animate-fade-in">
      {/* Header */}
      <div className="flex items-center gap-2 mb-1">
        <div className="w-2 h-2 rounded-full bg-cyan-500 animate-pulse-slow" />
        <span className="text-xs font-semibold uppercase tracking-widest text-cyan-400">Audio Player</span>
      </div>

      {/* Stethoscope Mode */}
      <div>
        <p className="text-xs text-gray-500 mb-2 uppercase tracking-wider">Mode <kbd className="ml-1 px-1 py-0.5 rounded bg-navy-700 text-gray-400 text-[10px]">1/2/3</kbd></p>
        <div className="flex gap-2">
          {(Object.keys(STETHOSCOPE_MODES) as StethoscopeMode[]).map((m, i) => (
            <button
              key={m}
              className={`mode-btn ${mode === m ? 'active' : ''}`}
              onClick={() => setMode(m)}
              title={STETHOSCOPE_MODES[m].description}
            >
              {i + 1}. {STETHOSCOPE_MODES[m].label}
            </button>
          ))}
        </div>
        <p className="text-xs text-gray-600 mt-1">{STETHOSCOPE_MODES[mode].description}</p>
      </div>

      {/* Error / loading */}
      {error && <p className="text-xs text-rose-400 bg-rose-500/10 rounded px-3 py-2">{error}</p>}
      {loading && <div className="h-1 bg-navy-700 rounded overflow-hidden"><div className="h-full w-1/2 bg-cyan-500 animate-scan rounded" /></div>}

      {/* Progress bar */}
      <div>
        <div
          className="w-full h-1.5 bg-navy-700 rounded-full cursor-pointer relative"
          onClick={(e) => {
            const rect = e.currentTarget.getBoundingClientRect()
            const pct  = (e.clientX - rect.left) / rect.width
            pauseOffsetRef.current = pct * duration
            if (isPlaying) {
              sourceRef.current?.stop()
              if (raf.current) cancelAnimationFrame(raf.current)
              buildGraph(pauseOffsetRef.current)
            }
          }}
        >
          <div
            className="absolute inset-y-0 left-0 bg-gradient-to-r from-cyan-600 to-cyan-400 rounded-full transition-all"
            style={{ width: `${progress}%` }}
          />
          <div
            className="absolute top-1/2 -translate-y-1/2 w-3 h-3 bg-cyan-400 rounded-full shadow-lg shadow-cyan-500/50"
            style={{ left: `calc(${progress}% - 6px)` }}
          />
        </div>
        <div className="flex justify-between text-[10px] text-gray-600 mt-1">
          <span>{fmt(currentTime)}</span>
          <span>{fmt(duration)}</span>
        </div>
      </div>

      {/* Controls */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-3">
          <button onClick={() => seekBy(-2)} className="text-gray-500 hover:text-cyan-400 transition-colors" title="← 2s">
            <SkipBack size={18} />
          </button>
          <button
            onClick={togglePlay}
            disabled={loading || !bufferRef.current}
            className="w-10 h-10 rounded-full bg-cyan-500 hover:bg-cyan-400 disabled:opacity-40 flex items-center justify-center transition-all shadow-lg shadow-cyan-500/30 hover:shadow-cyan-400/40 active:scale-95"
          >
            {isPlaying ? <Pause size={18} fill="white" color="white" /> : <Play size={18} fill="white" color="white" />}
          </button>
          <button onClick={() => seekBy(2)} className="text-gray-500 hover:text-cyan-400 transition-colors" title="→ 2s">
            <SkipForward size={18} />
          </button>
          <button
            onClick={() => setIsLooping(l => !l)}
            className={`transition-colors ${isLooping ? 'text-cyan-400' : 'text-gray-500 hover:text-gray-400'}`}
            title="Loop"
          >
            <Repeat size={16} />
          </button>
        </div>

        {/* Speed */}
        <div className="flex items-center gap-1">
          <Gauge size={14} className="text-gray-500" />
          {SPEEDS.map((s, i) => (
            <button
              key={s}
              onClick={() => setSpeedIdx(i)}
              className={`px-2 py-0.5 rounded text-xs transition-all ${speedIdx === i ? 'text-cyan-400 bg-cyan-500/20' : 'text-gray-500 hover:text-gray-400'}`}
            >
              {s}×
            </button>
          ))}
        </div>
      </div>

      {/* Gain slider */}
      <div className="flex items-center gap-3">
        <Volume2 size={14} className="text-gray-500 shrink-0" />
        <input
          type="range" min={GAIN_MIN} max={GAIN_MAX} step={1}
          value={gainDb}
          onChange={(e) => setGainDb(Number(e.target.value))}
          className="flex-1 accent-cyan-500 h-1"
        />
        <span className="text-xs text-gray-500 w-12 text-right">{gainDb} dB</span>
      </div>

      <p className="text-[10px] text-gray-600 italic">
        Space = play/pause · ←/→ = ±2s · 1/2/3 = mode
      </p>
    </div>
  )
}
