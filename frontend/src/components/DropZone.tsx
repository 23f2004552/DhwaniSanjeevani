'use client'

import { useCallback, useState } from 'react'
import { Upload, X, CheckCircle } from 'lucide-react'
import { uploadWav } from '@/lib/api'

interface DropZoneProps {
  onUploaded?: (id: number, filename: string) => void
}

export default function DropZone({ onUploaded }: DropZoneProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [status, setStatus]         = useState<'idle' | 'uploading' | 'done' | 'error'>('idle')
  const [message, setMessage]       = useState('')

  const handleFile = useCallback(async (file: File) => {
    if (!file.name.toLowerCase().endsWith('.wav')) {
      setStatus('error'); setMessage('Only WAV files are accepted.'); return
    }
    setStatus('uploading'); setMessage(`Uploading ${file.name}…`)
    try {
      const res = await uploadWav(file)
      setStatus('done'); setMessage(`${file.name} queued for analysis (ID: ${res.id})`)
      onUploaded?.(res.id, file.name)
      setTimeout(() => { setStatus('idle'); setMessage('') }, 4000)
    } catch (e: any) {
      setStatus('error'); setMessage(e.message)
    }
  }, [onUploaded])

  const onDrop = (e: React.DragEvent) => {
    e.preventDefault(); setIsDragging(false)
    const file = e.dataTransfer.files[0]
    if (file) handleFile(file)
  }

  return (
    <div
      onDragOver={(e) => { e.preventDefault(); setIsDragging(true) }}
      onDragLeave={() => setIsDragging(false)}
      onDrop={onDrop}
      className={`drop-zone p-8 text-center transition-all ${isDragging ? 'drag-over' : ''}`}
    >
      {status === 'idle' && (
        <>
          <Upload size={28} className="mx-auto text-gray-600 mb-3" />
          <p className="text-sm text-gray-500">Drag & drop a WAV file here</p>
          <p className="text-xs text-gray-600 mt-1">or</p>
          <label className="mt-2 inline-block cursor-pointer">
            <span className="btn-ghost text-xs mt-2 inline-block">Browse files</span>
            <input type="file" accept=".wav" className="hidden" onChange={(e) => {
              const f = e.target.files?.[0]
              if (f) handleFile(f)
              e.target.value = ''
            }} />
          </label>
        </>
      )}
      {status === 'uploading' && (
        <div className="text-cyan-400 text-sm animate-pulse">{message}</div>
      )}
      {status === 'done' && (
        <div className="flex items-center justify-center gap-2 text-emerald-400 text-sm">
          <CheckCircle size={16} /> {message}
        </div>
      )}
      {status === 'error' && (
        <div className="flex items-center justify-center gap-2 text-rose-400 text-sm">
          <X size={16} /> {message}
        </div>
      )}
    </div>
  )
}
