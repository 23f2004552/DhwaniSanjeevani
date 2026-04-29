'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { Mic, MicOff, Loader2, CheckCircle, XCircle, Settings2, ChevronDown } from 'lucide-react'

const API = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8001'

type RecordState = 'idle' | 'recording' | 'done' | 'error'

interface RecordButtonProps {
  onDone?: (filename: string) => void
}

const DURATION_OPTIONS = [5, 10, 15, 20, 30]

export default function RecordButton({ onDone }: RecordButtonProps) {
  const [state,    setState]    = useState<RecordState>('idle')
  const [message,  setMessage]  = useState('')
  const [percent,  setPercent]  = useState(0)
  const [error,    setError]    = useState<string | null>(null)
  const [filename, setFilename] = useState<string | null>(null)
  const [showCfg,  setShowCfg]  = useState(false)

  // Config
  const [port,     setPort]     = useState('COM6')
  const [seconds,  setSeconds]  = useState(10)

  const evtRef = useRef<EventSource | null>(null)
  // Countdown timer
  const [countdown, setCountdown] = useState(0)
  const timerRef = useRef<ReturnType<typeof setInterval> | null>(null)

  // Cleanup on unmount
  useEffect(() => () => {
    evtRef.current?.close()
    if (timerRef.current) clearInterval(timerRef.current)
  }, [])

  const startCountdown = useCallback((total: number) => {
    setCountdown(total)
    timerRef.current = setInterval(() => {
      setCountdown(prev => {
        if (prev <= 1) {
          if (timerRef.current) clearInterval(timerRef.current)
          return 0
        }
        return prev - 1
      })
    }, 1000)
  }, [])

  const startRecording = useCallback(async () => {
    if (state === 'recording') return

    setState('recording')
    setMessage(`Connecting to ${port}…`)
    setPercent(0)
    setError(null)
    setFilename(null)
    startCountdown(seconds)

    // Fire POST to start recording
    try {
      const res = await fetch(
        `${API}/api/record?port=${encodeURIComponent(port)}&seconds=${seconds}`,
        { method: 'POST' }
      )
      if (!res.ok) {
        const body = await res.json().catch(() => ({}))
        throw new Error(body.detail || `HTTP ${res.status}`)
      }
    } catch (e: any) {
      setState('error')
      setError(e.message)
      setPercent(0)
      if (timerRef.current) clearInterval(timerRef.current)
      return
    }

    // Subscribe to SSE progress stream
    const evtSource = new EventSource(`${API}/api/record/status`)
    evtRef.current = evtSource

    evtSource.onmessage = (e) => {
      const data = JSON.parse(e.data)

      if (data.type === 'record_progress' || data.type === 'record_state') {
        setMessage(data.message || '')
        setPercent(data.percent || 0)
      }
      if (data.type === 'record_done') {
        setState('done')
        setMessage('Saved! Analysis queued…')
        setPercent(100)
        setFilename(data.filename)
        onDone?.(data.filename)
        evtSource.close()
        if (timerRef.current) clearInterval(timerRef.current)
        // Auto-reset after 4 s
        setTimeout(() => { setState('idle'); setMessage(''); setPercent(0); setFilename(null) }, 4000)
      }
      if (data.type === 'record_error') {
        setState('error')
        setError(data.error)
        setPercent(0)
        evtSource.close()
        if (timerRef.current) clearInterval(timerRef.current)
      }
    }

    evtSource.onerror = () => {
      // SSE closed by server — poll fallback
      evtSource.close()
    }
  }, [state, port, seconds, startCountdown, onDone])

  // ── Render ─────────────────────────────────────────────────────────────────
  const isRecording = state === 'recording'
  const isDone      = state === 'done'
  const isError     = state === 'error'

  return (
    <div className="space-y-3">
      {/* Main button row */}
      <div className="flex items-center gap-3">
        {/* Record button */}
        <button
          id="record-btn"
          onClick={startRecording}
          disabled={isRecording}
          className={`
            relative flex items-center gap-2.5 px-5 py-3 rounded-xl font-semibold text-sm
            transition-all duration-200 overflow-hidden
            ${isRecording
              ? 'bg-rose-600/90 cursor-not-allowed shadow-lg shadow-rose-500/30'
              : isDone
              ? 'bg-emerald-600 hover:bg-emerald-500 shadow-lg shadow-emerald-500/30'
              : isError
              ? 'bg-rose-700 hover:bg-rose-600'
              : 'bg-gradient-to-r from-rose-600 to-rose-500 hover:from-rose-500 hover:to-rose-400 shadow-lg shadow-rose-500/30 hover:shadow-rose-400/40 active:scale-95'
            }
            text-white
          `}
        >
          {/* Pulse ring while recording */}
          {isRecording && (
            <span className="absolute inset-0 rounded-xl animate-ping bg-rose-500/30 pointer-events-none" />
          )}

          {/* Icon */}
          {isRecording ? (
            <span className="relative flex h-4 w-4 items-center justify-center">
              <span className="animate-ping absolute h-full w-full rounded-full bg-white/50" />
              <span className="relative h-2.5 w-2.5 rounded-full bg-white" />
            </span>
          ) : isDone ? (
            <CheckCircle size={17} />
          ) : isError ? (
            <XCircle size={17} />
          ) : (
            <Mic size={17} />
          )}

          {/* Label */}
          <span>
            {isRecording
              ? countdown > 0 ? `Recording… ${countdown}s` : 'Processing…'
              : isDone  ? 'Recorded!'
              : isError ? 'Retry'
              : 'Record Heartbeat'}
          </span>
        </button>

        {/* Settings toggle */}
        <button
          onClick={() => setShowCfg(c => !c)}
          disabled={isRecording}
          className="btn-ghost text-xs flex items-center gap-1.5 py-3"
          title="Recording settings"
        >
          <Settings2 size={13} />
          <ChevronDown size={11} className={`transition-transform ${showCfg ? 'rotate-180' : ''}`} />
        </button>
      </div>

      {/* Config panel */}
      {showCfg && !isRecording && (
        <div className="glass-card p-4 space-y-3 animate-fade-in">
          <p className="text-xs font-semibold text-gray-400 uppercase tracking-wider">Recording Settings</p>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-[10px] text-gray-500 uppercase tracking-wider block mb-1">Serial Port</label>
              <input
                type="text"
                value={port}
                onChange={e => setPort(e.target.value)}
                className="w-full px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-600 text-sm text-gray-300 font-mono focus:outline-none focus:border-cyan-500/50"
                placeholder="COM6"
              />
            </div>
            <div>
              <label className="text-[10px] text-gray-500 uppercase tracking-wider block mb-1">Duration (seconds)</label>
              <select
                value={seconds}
                onChange={e => setSeconds(Number(e.target.value))}
                className="w-full px-3 py-1.5 rounded-lg bg-navy-900 border border-navy-600 text-sm text-gray-300 focus:outline-none focus:border-cyan-500/50"
              >
                {DURATION_OPTIONS.map(s => (
                  <option key={s} value={s}>{s}s</option>
                ))}
              </select>
            </div>
          </div>
          <p className="text-[10px] text-gray-600">
            Baud: 250000 · Sample rate: 2000 Hz · DSP: bandpass + notch filters applied automatically
          </p>
        </div>
      )}

      {/* Progress bar */}
      {isRecording && (
        <div className="space-y-1.5 animate-fade-in">
          <div className="flex items-center justify-between text-xs text-gray-400">
            <span className="flex items-center gap-1.5">
              <Loader2 size={11} className="animate-spin text-rose-400" />
              {message}
            </span>
            <span className="font-mono text-rose-400">{percent}%</span>
          </div>
          <div className="h-1.5 bg-navy-700 rounded-full overflow-hidden">
            <div
              className="h-full rounded-full transition-all duration-500"
              style={{
                width: `${percent}%`,
                background: 'linear-gradient(90deg, #be123c, #f43f5e)',
              }}
            />
          </div>
          {/* Countdown ring */}
          {countdown > 0 && (
            <div className="flex items-center gap-2 pt-1">
              <div className="relative w-8 h-8 shrink-0">
                <svg className="w-8 h-8 -rotate-90" viewBox="0 0 36 36">
                  <circle cx="18" cy="18" r="15" fill="none" stroke="#30363d" strokeWidth="3" />
                  <circle
                    cx="18" cy="18" r="15" fill="none"
                    stroke="#f43f5e" strokeWidth="3"
                    strokeDasharray={`${2 * Math.PI * 15}`}
                    strokeDashoffset={`${2 * Math.PI * 15 * (1 - countdown / seconds)}`}
                    className="transition-all duration-1000"
                    strokeLinecap="round"
                  />
                </svg>
                <span className="absolute inset-0 flex items-center justify-center text-[9px] font-bold text-rose-400">
                  {countdown}
                </span>
              </div>
              <p className="text-[10px] text-gray-600">Hold the stethoscope steady against the chest</p>
            </div>
          )}
        </div>
      )}

      {/* Done message */}
      {isDone && filename && (
        <div className="flex items-center gap-2 text-xs text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded-lg px-3 py-2 animate-fade-in">
          <CheckCircle size={13} />
          <span>Saved: <code className="font-mono">{filename}</code> — analyzing now…</span>
        </div>
      )}

      {/* Error message */}
      {isError && error && (
        <div className="text-xs text-rose-400 bg-rose-500/10 border border-rose-500/20 rounded-lg px-3 py-2 animate-fade-in">
          <strong>Error:</strong> {error}
          {error.includes('COM') && (
            <p className="mt-1 text-rose-300/70">
              Make sure the stethoscope is connected and COM port is correct in settings above.
            </p>
          )}
        </div>
      )}
    </div>
  )
}
