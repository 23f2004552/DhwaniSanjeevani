'use client'

import { useEffect, useState } from 'react'
import { useSearchParams, useRouter } from 'next/navigation'
import { getRecording, spectrogramUrl } from '@/lib/api'
import { Recording } from '@/types'
import WaveformPlot from '@/components/WaveformPlot'
import VitalsPanel from '@/components/VitalsPanel'
import AICard from '@/components/AICard'
import Link from 'next/link'
import { ArrowLeft, GitCompare, Loader2 } from 'lucide-react'
import { listRecordings } from '@/lib/api'

import { Suspense } from 'react'

function CompareContent() {
  const params  = useSearchParams()
  const router  = useRouter()

  const aId = params.get('a') ? parseInt(params.get('a')!) : null
  const bId = params.get('b') ? parseInt(params.get('b')!) : null

  const [recA, setRecA]         = useState<Recording | null>(null)
  const [recB, setRecB]         = useState<Recording | null>(null)
  const [all,  setAll]          = useState<Recording[]>([])
  const [selA, setSelA]         = useState<string>(aId?.toString() ?? '')
  const [selB, setSelB]         = useState<string>(bId?.toString() ?? '')
  const [loading, setLoading]   = useState(false)

  useEffect(() => {
    listRecordings().then(setAll)
  }, [])

  useEffect(() => {
    if (selA) getRecording(parseInt(selA)).then(setRecA).catch(() => setRecA(null))
  }, [selA])

  useEffect(() => {
    if (selB) getRecording(parseInt(selB)).then(setRecB).catch(() => setRecB(null))
  }, [selB])

  const fmtDiff = (a: number | null, b: number | null, unit = '') => {
    if (a === null || b === null) return '—'
    const diff = a - b
    const sign = diff > 0 ? '+' : ''
    return `${sign}${diff.toFixed(1)}${unit}`
  }

  return (
    <main className="min-h-screen bg-navy-900 bg-grid-pattern bg-grid">
      <header className="border-b border-navy-700 bg-navy-900/80 backdrop-blur-md sticky top-0 z-50">
        <div className="max-w-7xl mx-auto px-6 h-14 flex items-center gap-4">
          <Link href="/" className="text-gray-500 hover:text-cyan-400 transition-colors">
            <ArrowLeft size={18} />
          </Link>
          <GitCompare size={16} className="text-cyan-400" />
          <span className="text-sm font-semibold text-white">Compare Recordings</span>
        </div>
      </header>

      <div className="max-w-7xl mx-auto px-6 py-6 space-y-6 animate-fade-in">

        {/* ── Selectors ─────────────────────────────────────────────────────── */}
        <div className="grid grid-cols-2 gap-6">
          {([
            { label: 'Recording A', sel: selA, setSel: setSelA, rec: recA },
            { label: 'Recording B', sel: selB, setSel: setSelB, rec: recB },
          ] as const).map(({ label, sel, setSel }) => (
            <div key={label} className="glass-card p-4">
              <p className="text-xs text-gray-500 uppercase tracking-wider mb-2">{label}</p>
              <select
                value={sel}
                onChange={(e) => setSel(e.target.value)}
                className="w-full bg-navy-800 border border-navy-600 rounded-lg px-3 py-2 text-sm text-gray-300 focus:outline-none focus:border-cyan-500/50"
              >
                <option value="">Select recording…</option>
                {all.map(r => (
                  <option key={r.id} value={r.id}>
                    {r.filename} {r.bpm ? `· ${Math.round(r.bpm)} BPM` : ''}
                  </option>
                ))}
              </select>
            </div>
          ))}
        </div>

        {/* ── Side-by-side content ──────────────────────────────────────────── */}
        {recA && recB && (
          <>
            {/* Waveforms */}
            <div className="grid grid-cols-2 gap-6">
              {[recA, recB].map((r, i) => (
                <div key={r.id} className="glass-card p-4 space-y-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-semibold text-cyan-400 uppercase tracking-wider">
                      Recording {i === 0 ? 'A' : 'B'}
                    </span>
                    <Link href={`/recordings/${r.id}`} className="text-xs text-gray-500 hover:text-cyan-400 transition-colors">
                      Open →
                    </Link>
                  </div>
                  <p className="text-xs text-gray-500 truncate">{r.filename}</p>
                  <WaveformPlot recording={r} />
                </div>
              ))}
            </div>

            {/* Spectrograms */}
            <div className="grid grid-cols-2 gap-6">
              {[recA, recB].map((r, i) => (
                <div key={r.id} className="glass-card p-4 space-y-2">
                  <span className="text-xs font-semibold text-cyan-400 uppercase tracking-wider">
                    Spectrogram {i === 0 ? 'A' : 'B'}
                  </span>
                  {r.analysis_status === 'done' ? (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img src={spectrogramUrl(r.id)} alt="spectrogram" className="w-full rounded-lg" />
                  ) : (
                    <div className="h-32 flex items-center justify-center text-gray-600 text-xs">
                      <Loader2 size={14} className="animate-spin mr-2" /> Not ready
                    </div>
                  )}
                </div>
              ))}
            </div>

            {/* Vitals diff */}
            <div className="glass-card p-6">
              <h3 className="text-sm font-semibold text-white mb-4">Vitals Comparison</h3>
              <div className="overflow-x-auto">
                <table className="w-full dhwani-table text-sm">
                  <thead>
                    <tr>
                      <th className="text-left py-2 px-3">Vital</th>
                      <th className="text-center py-2 px-3">Recording A</th>
                      <th className="text-center py-2 px-3">Recording B</th>
                      <th className="text-center py-2 px-3">Difference (A−B)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {[
                      { label: 'BPM',          a: recA.bpm,           b: recB.bpm,           unit: '' },
                      { label: 'S1/S2 Ratio',  a: recA.s1_s2_ratio,  b: recB.s1_s2_ratio,   unit: '' },
                      { label: 'Systole (ms)', a: recA.systole_ms,    b: recB.systole_ms,    unit: 'ms' },
                      { label: 'Diastole (ms)', a: recA.diastole_ms,  b: recB.diastole_ms,   unit: 'ms' },
                    ].map(({ label, a, b, unit }) => (
                      <tr key={label}>
                        <td className="py-2 px-3 text-gray-400">{label}</td>
                        <td className="py-2 px-3 text-center font-mono text-gray-300">{a?.toFixed(1) ?? '—'}{unit}</td>
                        <td className="py-2 px-3 text-center font-mono text-gray-300">{b?.toFixed(1) ?? '—'}{unit}</td>
                        <td className={`py-2 px-3 text-center font-mono font-bold ${
                          a !== null && b !== null && a > b ? 'text-amber-400' :
                          a !== null && b !== null && a < b ? 'text-cyan-400' : 'text-gray-600'
                        }`}>
                          {fmtDiff(a, b, unit)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* AI side-by-side */}
            {/* <div className="grid grid-cols-2 gap-6">
              <AICard recording={recA} />
              <AICard recording={recB} />
            </div> */}
          </>
        )}

        {(!recA || !recB) && (
          <div className="glass-card p-12 text-center text-gray-600">
            <GitCompare size={32} className="mx-auto mb-3 opacity-30" />
            <p>Select two recordings above to compare them side-by-side.</p>
          </div>
        )}
      </div>
    </main>
  )
}

export default function ComparePage() {
  return (
    <Suspense fallback={<div className="min-h-screen bg-navy-900 flex items-center justify-center text-cyan-400"><Loader2 className="animate-spin" /></div>}>
      <CompareContent />
    </Suspense>
  )
}
