// API utility — all calls go through this module

const BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000'

export async function apiFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options?.headers,
    },
  })
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API ${path} → ${res.status}: ${text}`)
  }
  return res.json() as Promise<T>
}

export function audioUrl(id: number) {
  return `${BASE}/api/recordings/${id}/audio`
}

export function spectrogramUrl(id: number) {
  return `${BASE}/api/recordings/${id}/spectrogram`
}

export function reportUrl(id: number, patientName = '') {
  return `${BASE}/api/recordings/${id}/report?patient_name=${encodeURIComponent(patientName)}`
}

export function waveformUrl(id: number, downsample = 4) {
  return `${BASE}/api/recordings/${id}/waveform?downsample=${downsample}`
}

export function sseUrl() {
  return `${BASE}/api/events`
}

export async function listRecordings() {
  return apiFetch<import('@/types').Recording[]>('/api/recordings')
}

export async function getRecording(id: number) {
  return apiFetch<import('@/types').Recording>(`/api/recordings/${id}`)
}

export async function reanalyze(id: number) {
  return apiFetch<{ status: string; id: number }>(`/api/analyze/${id}`, { method: 'POST' })
}

export async function uploadWav(file: File) {
  const form = new FormData()
  form.append('file', file)
  const res = await fetch(`${BASE}/api/upload`, { method: 'POST', body: form })
  if (!res.ok) throw new Error(await res.text())
  return res.json()
}

export async function getWaveform(id: number, downsample = 4) {
  return apiFetch<{
    times: number[]
    amplitudes: number[]
    sample_rate: number
    downsample: number
  }>(waveformUrl(id, downsample).replace(BASE, ''))
}
