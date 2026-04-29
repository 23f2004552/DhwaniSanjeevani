'use client'

import { Recording, VITAL_TOOLTIPS } from '@/types'
import { Info, Heart, Activity, Zap, Timer, TrendingUp, AlertTriangle, WifiOff, CheckCircle } from 'lucide-react'
import { useState } from 'react'

function VitalCard({
  label, value, unit, tooltip, icon: Icon, colorClass
}: {
  label: string; value: string | number | null; unit?: string
  tooltip?: string; icon?: any; colorClass?: string
}) {
  const [show, setShow] = useState(false)
  return (
    <div className="vital-card relative group">
      <div className="flex items-start justify-between mb-1">
        <div className="flex items-center gap-1.5">
          {Icon && <Icon size={13} className={colorClass || 'text-cyan-500'} />}
          <span className="text-[10px] uppercase tracking-wider text-gray-500 font-medium">{label}</span>
        </div>
        {tooltip && (
          <button
            className="text-gray-600 hover:text-cyan-400 transition-colors"
            onMouseEnter={() => setShow(true)}
            onMouseLeave={() => setShow(false)}
            onClick={() => setShow(s => !s)}
          >
            <Info size={11} />
          </button>
        )}
      </div>
      <div className={`text-2xl font-bold font-mono ${colorClass || 'text-white'}`}>
        {value !== null && value !== undefined ? value : <span className="text-gray-600 text-base">—</span>}
        {value !== null && value !== undefined && unit && (
          <span className="text-sm font-normal text-gray-500 ml-1">{unit}</span>
        )}
      </div>
      {show && tooltip && (
        <div className="absolute top-0 left-0 right-0 z-20 p-3 rounded-lg bg-navy-700 border border-navy-600 shadow-xl text-xs text-gray-300 leading-relaxed" style={{ bottom: 'calc(100% + 4px)', top: 'auto' }}>
          {tooltip}
        </div>
      )}
    </div>
  )
}

interface VitalsPanelProps {
  recording: Recording
}

export default function VitalsPanel({ recording: r }: VitalsPanelProps) {
  const fmt = (v: number | null, d = 1) => v !== null && v !== undefined ? v.toFixed(d) : null
  const bpmColor = r.bpm
    ? r.bpm < 60 ? 'text-amber-400'
    : r.bpm > 100 ? 'text-rose-400'
    : 'text-emerald-400'
    : 'text-white'

  const noSignal = (r as any).signal_label === 'no_signal'
  const signalQuality: number | null = (r as any).signal_quality ?? null

  // If no cardiac signal — show full-width warning instead of vitals
  if (noSignal) {
    return (
      <div className="space-y-3 animate-fade-in">
        <p className="text-xs font-semibold uppercase tracking-widest text-cyan-400 mb-2 flex items-center gap-2">
          <Heart size={12} className="animate-heartbeat" /> Cardiac Vitals
        </p>
        <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 p-5 flex flex-col items-center gap-3 text-center">
          <WifiOff size={28} className="text-amber-400" />
          <div>
            <p className="text-sm font-semibold text-amber-300">No Cardiac Signal Detected</p>
            <p className="text-xs text-amber-400/70 mt-1 leading-relaxed">
              The stethoscope was not placed on the chest during this recording,
              or the signal was too weak to detect heart sounds.
            </p>
          </div>
          <div className="text-xs text-amber-500/60 bg-amber-500/10 rounded-lg px-3 py-1.5">
            Quality score: {signalQuality ?? 0}/100 — threshold is 30
          </div>
          <p className="text-[10px] text-gray-600">
            Place the stethoscope firmly on the left chest (apex or aortic area) and record again.
          </p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-3 animate-fade-in">
      <p className="text-xs font-semibold uppercase tracking-widest text-cyan-400 mb-2 flex items-center gap-2">
        <Heart size={12} className="animate-heartbeat" /> Cardiac Vitals
      </p>

      <div className="grid grid-cols-2 gap-3">
        <VitalCard
          label="Heart Rate"
          value={fmt(r.bpm, 0)}
          unit="BPM"
          tooltip={VITAL_TOOLTIPS.bpm}
          icon={Heart}
          colorClass={bpmColor}
        />

        <VitalCard
          label="S1/S2 Ratio"
          value={fmt(r.s1_s2_ratio, 3)}
          tooltip={VITAL_TOOLTIPS.s1_s2_ratio}
          icon={Zap}
          colorClass="text-purple-400"
        />
        <VitalCard
          label="Systole"
          value={fmt(r.systole_ms, 0)}
          unit="ms"
          tooltip={VITAL_TOOLTIPS.systole_ms}
          icon={Timer}
          colorClass="text-amber-400"
        />
        <VitalCard
          label="Diastole"
          value={fmt(r.diastole_ms, 0)}
          unit="ms"
          tooltip={VITAL_TOOLTIPS.diastole_ms}
          icon={Timer}
          colorClass="text-emerald-400"
        />
      </div>

      <div className="vital-card">
        <span className="text-[10px] uppercase tracking-wider text-gray-500">Dominant Frequency</span>
        <div className="text-xl font-mono font-bold text-white mt-1">
          {r.dominant_freq_hz ? `${r.dominant_freq_hz} Hz` : <span className="text-gray-600 text-base">—</span>}
        </div>
        <span className="text-[10px] text-gray-600">{VITAL_TOOLTIPS.dominant_freq_hz}</span>
      </div>

      {r.duration_s && (
        <div className="vital-card">
          <div className="flex justify-between items-center">
            <span className="text-[10px] text-gray-500 uppercase tracking-wider">Recording Info</span>
          </div>
          <div className="mt-1 space-y-1 text-xs text-gray-400">
            <div className="flex justify-between">
              <span>Duration</span><span className="font-mono text-gray-300">{r.duration_s}s</span>
            </div>
            <div className="flex justify-between">
              <span>Sample Rate</span><span className="font-mono text-gray-300">{r.sample_rate} Hz</span>
            </div>
            <div className="flex justify-between">
              <span>S1 peaks</span><span className="font-mono text-cyan-400">{r.s1_peaks.length}</span>
            </div>
            <div className="flex justify-between">
              <span>S2 peaks</span><span className="font-mono text-emerald-400">{r.s2_peaks.length}</span>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
