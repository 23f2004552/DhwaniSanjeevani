'use client'

import { Recording } from '@/types'
import { format } from 'date-fns'
import { Play, Loader2, CheckCircle, XCircle, Clock } from 'lucide-react'
import Link from 'next/link'

interface RecordingsTableProps {
  recordings: Recording[]
  loading?: boolean
}

function StatusIcon({ status }: { status: Recording['analysis_status'] }) {
  switch (status) {
    case 'done':    return <CheckCircle size={14} className="text-emerald-400" />
    case 'error':   return <XCircle     size={14} className="text-rose-400"    />
    case 'running': return <Loader2     size={14} className="text-amber-400 animate-spin" />
    default:        return <Clock       size={14} className="text-gray-500"    />
  }
}

function AIBadge({ cls, conf }: { cls: string | null; conf: number | null }) {
  if (!cls) return <span className="badge-pending text-[10px] px-2 py-0.5 rounded-full">Pending</span>
  const isNormal = cls.toLowerCase() === 'normal'
  return (
    <span className={`text-[10px] px-2 py-0.5 rounded-full font-semibold
      ${isNormal ? 'badge-normal' : 'badge-abnormal'}`}>
      {cls} {conf ? `· ${Math.round(conf * 100)}%` : ''}
    </span>
  )
}

export default function RecordingsTable({ recordings, loading }: RecordingsTableProps) {
  if (loading) {
    return (
      <div className="flex items-center justify-center py-16 text-gray-500">
        <Loader2 size={20} className="animate-spin mr-2" />
        Loading recordings…
      </div>
    )
  }

  if (recordings.length === 0) {
    return (
      <div className="text-center py-16 text-gray-600">
        <div className="text-4xl mb-3">🫀</div>
        <p className="text-sm">No recordings yet.</p>
        <p className="text-xs mt-1">Drop a WAV into the recordings folder or upload one.</p>
      </div>
    )
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full dhwani-table">
        <thead>
          <tr>
            <th className="text-left py-3 px-3">Status</th>
            <th className="text-left py-3 px-3">Timestamp</th>
            <th className="text-left py-3 px-3">File</th>
            <th className="text-left py-3 px-3">Duration</th>
            <th className="text-left py-3 px-3">BPM</th>
            {/* <th className="text-left py-3 px-3">AI Classification</th> */}
            <th className="text-left py-3 px-3">Action</th>
          </tr>
        </thead>
        <tbody>
          {recordings.map((r) => (
            <tr key={r.id} className="group cursor-pointer">
              <td className="py-3 px-3">
                <StatusIcon status={r.analysis_status} />
              </td>
              <td className="py-3 px-3 text-xs text-gray-400 font-mono">
                {r.timestamp ? format(new Date(r.timestamp), 'dd MMM HH:mm:ss') : '—'}
              </td>
              <td className="py-3 px-3 text-xs text-gray-300 max-w-[200px] truncate" title={r.filename}>
                {r.filename}
              </td>
              <td className="py-3 px-3 text-xs font-mono text-gray-400">
                {r.duration_s ? `${r.duration_s}s` : '—'}
              </td>
              <td className="py-3 px-3">
                {r.bpm ? (
                  <span className={`text-sm font-bold font-mono ${
                    r.bpm < 60 ? 'text-amber-400' : r.bpm > 100 ? 'text-rose-400' : 'text-emerald-400'
                  }`}>
                    {Math.round(r.bpm)}
                  </span>
                ) : '—'}
              </td>
              {/* <td className="py-3 px-3">
                <AIBadge cls={r.ai_class} conf={r.ai_confidence} />
              </td> */}
              <td className="py-3 px-3">
                <Link
                  href={`/recordings/${r.id}`}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium
                    border border-navy-600 text-gray-500 hover:text-cyan-400 hover:border-cyan-500/40
                    transition-all group-hover:border-cyan-500/30"
                >
                  <Play size={11} /> Analyze
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
