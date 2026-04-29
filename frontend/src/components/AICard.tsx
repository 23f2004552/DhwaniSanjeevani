'use client'

import { Recording } from '@/types'
import { BarChart, Bar, XAxis, YAxis, Cell, ResponsiveContainer, Tooltip } from 'recharts'
import { Brain, Shield, Eye, EyeOff, AlertTriangle } from 'lucide-react'
import { useState } from 'react'

interface AICardProps {
  recording: Recording
  onToggleSaliency?: () => void
  showSaliency?: boolean
}

function ClassBadge({ cls }: { cls: string }) {
  const isNormal = cls.toLowerCase() === 'normal'
  return (
    <span className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-sm font-semibold
      ${isNormal ? 'bg-emerald-500/20 text-emerald-400 border border-emerald-500/40' : 'bg-rose-500/20 text-rose-400 border border-rose-500/40'}`}>
      {isNormal ? '✓' : '⚠'} {cls}
    </span>
  )
}

export default function AICard({ recording: r, onToggleSaliency, showSaliency }: AICardProps) {
  const probs = r.ai_probabilities

  const chartData = Object.entries(probs).map(([label, prob]) => ({
    label,
    value: Math.round(prob * 1000) / 10,
    color: label.toLowerCase() === 'normal' ? '#10b981' : '#f43f5e',
  }))

  const confidence = r.ai_confidence !== null ? Math.round(r.ai_confidence * 1000) / 10 : null

  if (r.analysis_status === 'pending' || r.analysis_status === 'running') {
    return (
      <div className="glass-card p-5 animate-fade-in">
        <div className="flex items-center gap-2 mb-4">
          <Brain size={16} className="text-purple-400 animate-pulse" />
          <span className="text-xs font-semibold uppercase tracking-widest text-purple-400">AI Analysis</span>
        </div>
        <div className="text-center py-8 text-gray-500">
          <div className="w-8 h-8 border-2 border-purple-500 border-t-transparent rounded-full animate-spin mx-auto mb-3" />
          <p className="text-sm">{r.analysis_status === 'running' ? 'Running inference…' : 'Queued for analysis…'}</p>
        </div>
      </div>
    )
  }

  if (r.analysis_status === 'error') {
    return (
      <div className="glass-card p-5 border-rose-500/20 animate-fade-in">
        <div className="flex items-center gap-2 mb-3">
          <AlertTriangle size={16} className="text-rose-400" />
          <span className="text-xs font-semibold uppercase tracking-widest text-rose-400">Analysis Error</span>
        </div>
        <p className="text-xs text-gray-500">{r.error_message || 'Unknown error'}</p>
      </div>
    )
  }

  return (
    <div className="glass-card p-5 space-y-4 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Brain size={16} className="text-purple-400" />
          <span className="text-xs font-semibold uppercase tracking-widest text-purple-400">AI Findings</span>
        </div>
        {onToggleSaliency && (
          <button
            onClick={onToggleSaliency}
            className={`flex items-center gap-1.5 text-xs px-2 py-1 rounded transition-all border
              ${showSaliency ? 'text-rose-400 border-rose-500/40 bg-rose-500/10' : 'text-gray-500 border-navy-600 hover:text-rose-400'}`}
          >
            {showSaliency ? <EyeOff size={12} /> : <Eye size={12} />}
            AI Attention
          </button>
        )}
      </div>

      {/* Classification badge */}
      {r.ai_class && (
        <div className="flex items-center justify-between">
          <ClassBadge cls={r.ai_class} />
          {confidence !== null && (
            <div className="text-right">
              <div className="text-lg font-bold font-mono text-white">{confidence}%</div>
              <div className="text-[10px] text-gray-500">confidence</div>
            </div>
          )}
        </div>
      )}

      {/* Confidence bar */}
      {confidence !== null && (
        <div className="space-y-1">
          <div className="prob-bar">
            <div
              className="prob-bar-fill"
              style={{
                width: `${confidence}%`,
                background: r.ai_class?.toLowerCase() === 'normal'
                  ? 'linear-gradient(90deg, #059669, #10b981)'
                  : 'linear-gradient(90deg, #be123c, #f43f5e)',
              }}
            />
          </div>
        </div>
      )}

      {/* Probability chart */}
      {chartData.length > 0 && (
        <div>
          <p className="text-[10px] uppercase tracking-wider text-gray-500 mb-2">Class Probabilities</p>
          <div className="space-y-2">
            {chartData.map(d => (
              <div key={d.label} className="space-y-0.5">
                <div className="flex justify-between text-xs">
                  <span className="text-gray-400">{d.label}</span>
                  <span className="font-mono" style={{ color: d.color }}>{d.value}%</span>
                </div>
                <div className="prob-bar">
                  <div
                    className="prob-bar-fill"
                    style={{ width: `${d.value}%`, background: d.color }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

    </div>
  )
}
