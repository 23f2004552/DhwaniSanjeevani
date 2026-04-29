// Shared TypeScript types for Dhwani-Sanjeevani

export interface Recording {
  id: number
  filename: string
  timestamp: string | null
  duration_s: number | null
  sample_rate: number | null

  // Vitals
  bpm: number | null
  hrv_rmssd: number | null
  hrv_sdnn: number | null
  s1_s2_ratio: number | null
  systole_ms: number | null
  diastole_ms: number | null
  dominant_freq_hz: number | null

  // Peaks (sample indices)
  s1_peaks: number[]
  s2_peaks: number[]

  // AI
  ai_class: string | null
  ai_confidence: number | null
  ai_probabilities: Record<string, number>
  ai_saliency: number[]

  analysis_status: 'pending' | 'running' | 'done' | 'error'
  error_message: string | null
}

export type StethoscopeMode = 'bell' | 'diaphragm' | 'extended'

export interface ModeConfig {
  label: string
  description: string
  lowHz: number
  highHz: number
}

export const STETHOSCOPE_MODES: Record<StethoscopeMode, ModeConfig> = {
  bell: {
    label: 'Bell',
    description: '20–200 Hz — S3, S4, mitral stenosis',
    lowHz: 20,
    highHz: 200,
  },
  diaphragm: {
    label: 'Diaphragm',
    description: '100–500 Hz — S1, S2, most murmurs',
    lowHz: 100,
    highHz: 500,
  },
  extended: {
    label: 'Extended',
    description: '20–1000 Hz — full range',
    lowHz: 20,
    highHz: 1000,
  },
}

export const VITAL_TOOLTIPS: Record<string, string> = {
  bpm:           'Heart Rate — Number of heartbeats per minute derived from S1-to-S1 intervals.',
  hrv_rmssd:     'HRV RMSSD — Root Mean Square of Successive Differences between heartbeats. Higher = more variability = generally healthier autonomic function.',
  hrv_sdnn:      'HRV SDNN — Standard Deviation of NN intervals. A global measure of heart rate variability.',
  s1_s2_ratio:   'S1/S2 Ratio — Amplitude ratio of the first heart sound (lub) to the second (dub). Normally close to 1.',
  systole_ms:    'Systole — Time between S1 and S2 (the ventricles contract). Normal range: ~250–350 ms.',
  diastole_ms:   'Diastole — Time between S2 and the next S1 (heart at rest). Longer than systole in normal hearts.',
  dominant_freq_hz: 'Dominant Frequency — The spectral peak of the cardiac acoustic signal in the 20–500 Hz band.',
}
