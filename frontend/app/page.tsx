'use client'

import { useCallback, useEffect, useRef, useState } from 'react'
import { AnimatePresence, motion } from 'framer-motion'

const API = process.env.NEXT_PUBLIC_API_URL ?? 'http://localhost:8000'
const EASE = [0.16, 1, 0.3, 1] as const

type Stage = 'idle' | 'uploading' | 'processing' | 'done' | 'error'

const PROCESS_STATES = [
  { label: 'Preparing Frames', sub: 'Extracting and normalizing source footage' },
  { label: 'Stabilizing Motion', sub: 'Applying optical flow consistency' },
  { label: 'Rendering Structure', sub: 'Generating tactical edge render' },
  { label: 'Finalizing Output', sub: 'Encoding H.264 video file' },
]

// Keys must match the profile names in backend/config/style_profiles.json
const PROFILES = [
  { key: 'default', label: 'Tactical Sketch' },
  { key: 'high_contrast', label: 'High Contrast' },
  { key: 'soft_sketch', label: 'Soft Sketch' },
] as const

export default function Home() {
  const [stage, setStage] = useState<Stage>('idle')
  const [isDragging, setIsDragging] = useState(false)
  const [jobId, setJobId] = useState<string | null>(null)
  const [progress, setProgress] = useState(0)
  const [stateIdx, setStateIdx] = useState(0)
  const [serverStage, setServerStage] = useState('')
  const [videoUrl, setVideoUrl] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [theme, setTheme] = useState<'dark' | 'light'>('dark')
  const [glowPos, setGlowPos] = useState({ x: -999, y: -999 })
  const [profile, setProfile] = useState<string>(PROFILES[0].key)

  const fileRef = useRef<HTMLInputElement>(null)
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const stepRef = useRef<ReturnType<typeof setInterval> | null>(null)
  const zoneRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', theme)
  }, [theme])

  // Rotate processing state labels
  useEffect(() => {
    if (stage === 'processing') {
      setStateIdx(0)
      let i = 0
      stepRef.current = setInterval(() => {
        i = Math.min(i + 1, PROCESS_STATES.length - 1)
        setStateIdx(i)
      }, 2500)
    }
    return () => { if (stepRef.current) clearInterval(stepRef.current) }
  }, [stage])

  const handleFile = useCallback(async (file: File) => {
    if (!file.type.startsWith('video/')) {
      setError('Please upload a video file.')
      return
    }
    setError(null)
    setStage('uploading')

    try {
      const form = new FormData()
      form.append('file', file)
      const up = await fetch(`${API}/upload`, { method: 'POST', body: form })
      if (!up.ok) throw new Error(await up.text())
      const { job_id } = await up.json()
      setJobId(job_id)

      const proc = await fetch(`${API}/process/${job_id}?profile=${profile}`, { method: 'POST' })
      if (!proc.ok) throw new Error(await proc.text())
      setStage('processing')

      pollRef.current = setInterval(async () => {
        try {
          const s = await (await fetch(`${API}/status/${job_id}`)).json()
          setProgress(s.progress ?? 0)
          setServerStage(s.stage ?? '')
          if (s.status === 'done') {
            clearInterval(pollRef.current!)
            setVideoUrl(`${API}/stream/${job_id}`)
            setStage('done')
          } else if (s.status === 'error') {
            clearInterval(pollRef.current!)
            setError(s.error || 'Processing failed.')
            setStage('error')
          }
        } catch { /* keep polling */ }
      }, 800)
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : 'Something went wrong.')
      setStage('error')
    }
  }, [profile])

  useEffect(() => () => {
    if (pollRef.current) clearInterval(pollRef.current)
    if (stepRef.current) clearInterval(stepRef.current)
  }, [])

  const onDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault(); setIsDragging(false)
    const f = e.dataTransfer.files?.[0]
    if (f) handleFile(f)
  }, [handleFile])

  const onZoneMouseMove = useCallback((e: React.MouseEvent<HTMLDivElement>) => {
    const rect = zoneRef.current?.getBoundingClientRect()
    if (!rect) return
    setGlowPos({ x: e.clientX - rect.left, y: e.clientY - rect.top })
  }, [])

  const reset = () => {
    if (pollRef.current) clearInterval(pollRef.current)
    if (stepRef.current) clearInterval(stepRef.current)
    setStage('idle'); setJobId(null); setProgress(0)
    setStateIdx(0); setServerStage(''); setVideoUrl(null); setError(null)
  }

  return (
    <div style={{ minHeight: '100vh', background: 'var(--bg-primary)', color: 'var(--text-primary)', display: 'flex', flexDirection: 'column' }}>

      {/* ── Top Bar ── */}
      <header style={{
        position: 'fixed', top: 0, left: 0, right: 0, zIndex: 100,
        height: 52, display: 'flex', alignItems: 'center',
        justifyContent: 'space-between', padding: '0 48px',
        borderBottom: '1px solid var(--stroke)',
        background: 'var(--bg-primary)',
        backdropFilter: 'none',
      }}>
        <span className="display" style={{ fontSize: 12, fontWeight: 600, letterSpacing: '0.1em', textTransform: 'uppercase', color: 'var(--text-tertiary)' }}>
          TSE
        </span>

        <div style={{ display: 'flex', alignItems: 'center', gap: 16 }}>
          {/* Status */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 7 }}>
            <motion.span
              animate={{ opacity: stage === 'processing' ? [1, 0.3, 1] : 1 }}
              transition={{ duration: 1.6, repeat: Infinity }}
              style={{
                width: 5, height: 5, borderRadius: '50%', display: 'inline-block',
                background:
                  stage === 'processing' ? 'var(--accent)' :
                    stage === 'done' ? '#4ADE80' :
                      stage === 'error' ? '#F87171' :
                        'var(--text-tertiary)',
              }}
            />
            <span style={{ fontSize: 12, color: 'var(--text-tertiary)', letterSpacing: '0.01em' }}>
              {stage === 'idle' ? 'Ready' :
                stage === 'uploading' ? 'Uploading' :
                  stage === 'processing' ? 'Processing' :
                    stage === 'done' ? 'Complete' : 'Error'}
            </span>
          </div>

          {/* Divider */}
          <span style={{ width: 1, height: 14, background: 'var(--stroke)', display: 'inline-block' }} />

          {/* Theme */}
          <button
            id="theme-toggle"
            onClick={() => setTheme(t => t === 'dark' ? 'light' : 'dark')}
            style={{
              padding: '4px 12px', borderRadius: 6, border: '1px solid var(--stroke)',
              background: 'transparent', color: 'var(--text-secondary)',
              fontSize: 12, fontWeight: 500, cursor: 'pointer', letterSpacing: '0.01em',
            }}
          >
            {theme === 'dark' ? 'Light' : 'Dark'}
          </button>
        </div>
      </header>

      {/* ── Canvas ── */}
      <main style={{
        flex: 1, marginTop: 52, display: 'flex',
        alignItems: 'center', justifyContent: 'center',
        padding: '64px 64px',
      }}>
        <AnimatePresence mode="wait">

          {/* ══════════════════════════════════════
              IDLE + ERROR
          ══════════════════════════════════════ */}
          {(stage === 'idle' || stage === 'error') && (
            <motion.div
              key="idle"
              initial={{ opacity: 0, y: 14 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -10 }}
              transition={{ duration: 0.32, ease: EASE }}
              style={{ width: '100%', maxWidth: 540, display: 'flex', flexDirection: 'column', gap: 48 }}
            >
              {/* ── Headline ── */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <h1 className="display" style={{
                  fontSize: 30, fontWeight: 600, letterSpacing: '-0.03em',
                  lineHeight: 1.1, color: 'var(--text-primary)',
                }}>
                  Tactical Sketch Engine
                </h1>
                <p style={{ fontSize: 14, color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                  Upload football footage and receive a clean, minimalist<br />
                  tactical-style animation — rendered with classical computer vision.
                </p>
              </div>

              {/* ── Upload Zone ── */}
              <motion.div
                ref={zoneRef}
                className="panel upload-zone"
                onClick={() => fileRef.current?.click()}
                onDragOver={e => { e.preventDefault(); setIsDragging(true) }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={onDrop}
                onMouseMove={onZoneMouseMove}
                onMouseLeave={() => setGlowPos({ x: -999, y: -999 })}
                animate={{
                  scale: isDragging ? 1.012 : 1,
                  boxShadow: isDragging
                    ? `0 0 0 1px var(--accent), 0 24px 64px rgba(94,230,255,0.12), 0 4px 6px rgba(0,0,0,0.2)`
                    : `var(--panel-shadow)`,
                }}
                transition={{ duration: 0.24, ease: EASE }}
                style={{ padding: '56px 40px', userSelect: 'none' }}
              >
                {/* Cursor glow */}
                <div className="glow" style={{
                  left: glowPos.x, top: glowPos.y,
                  opacity: glowPos.x < 0 ? 0 : 1,
                }} />

                <div style={{ position: 'relative', zIndex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20 }}>
                  {/* Icon */}
                  <div style={{
                    width: 44, height: 44, borderRadius: 11,
                    border: '1px solid var(--stroke-hover)',
                    background: 'var(--bg-hover)',
                    display: 'flex', alignItems: 'center', justifyContent: 'center',
                  }}>
                    <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
                      <path d="M9 2v10M5 8l4-4 4 4M3 16h12" stroke="var(--text-secondary)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  </div>

                  <div style={{ textAlign: 'center', display: 'flex', flexDirection: 'column', gap: 5 }}>
                    <p style={{ fontSize: 15, fontWeight: 500, color: 'var(--text-primary)', letterSpacing: '-0.01em' }}>
                      {isDragging ? 'Release to begin processing' : 'Drop footage here'}
                    </p>
                    <p style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>
                      MP4 · MOV · AVI · MKV · WebM — up to 500 MB
                    </p>
                  </div>

                  <button
                    onClick={e => { e.stopPropagation(); fileRef.current?.click() }}
                    style={{
                      padding: '7px 18px', borderRadius: 8,
                      border: '1px solid var(--stroke)',
                      background: 'var(--bg-hover)',
                      color: 'var(--text-secondary)',
                      fontSize: 13, fontWeight: 500, cursor: 'pointer',
                    }}
                  >
                    Browse files
                  </button>
                </div>
              </motion.div>

              {/* Style selector */}
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <span style={{ fontSize: 12, color: 'var(--text-tertiary)', marginRight: 4 }}>Profile</span>
                {PROFILES.map(({ key, label }) => {
                  const active = key === profile
                  return (
                    <button
                      key={key}
                      onClick={() => setProfile(key)}
                      aria-pressed={active}
                      style={{
                        padding: '4px 10px', borderRadius: 6,
                        border: `1px solid ${active ? 'var(--accent)' : 'var(--stroke)'}`,
                        background: active ? 'var(--accent-soft)' : 'transparent',
                        color: active ? 'var(--accent)' : 'var(--text-tertiary)',
                        fontSize: 12, fontWeight: 500, cursor: 'pointer',
                        transition: 'color var(--t) var(--ease), border-color var(--t) var(--ease), background var(--t) var(--ease)',
                      }}
                    >
                      {label}
                    </button>
                  )
                })}
              </div>

              {/* Error */}
              {stage === 'error' && error && (
                <motion.div
                  initial={{ opacity: 0, y: 6 }}
                  animate={{ opacity: 1, y: 0 }}
                  className="panel"
                  style={{ padding: '12px 16px', display: 'flex', justifyContent: 'space-between', alignItems: 'center', borderLeft: '2px solid #F87171' }}
                >
                  <p style={{ fontSize: 13, color: '#F87171' }}>{error}</p>
                  <button onClick={reset} style={{ fontSize: 12, color: 'var(--text-tertiary)', background: 'none', border: 'none', cursor: 'pointer' }}>✕</button>
                </motion.div>
              )}
            </motion.div>
          )}

          {/* ══════════════════════════════════════
              UPLOADING
          ══════════════════════════════════════ */}
          {stage === 'uploading' && (
            <motion.div
              key="uploading"
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.24 }}
              style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 20 }}
            >
              <Spinner />
              <p style={{ fontSize: 13, color: 'var(--text-secondary)' }}>Uploading footage…</p>
            </motion.div>
          )}

          {/* ══════════════════════════════════════
              PROCESSING
          ══════════════════════════════════════ */}
          {stage === 'processing' && (
            <motion.div
              key="processing"
              initial={{ opacity: 0, y: 16 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -12 }}
              transition={{ duration: 0.4, ease: EASE }}
              style={{ width: '100%', maxWidth: 480, display: 'flex', flexDirection: 'column', gap: 48 }}
            >
              {/* State label — large, crossfading */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
                <AnimatePresence mode="wait">
                  <motion.h2
                    key={stateIdx}
                    className="display"
                    initial={{ opacity: 0, y: 8 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -6 }}
                    transition={{ duration: 0.32, ease: EASE }}
                    style={{ fontSize: 32, fontWeight: 600, letterSpacing: '-0.03em', lineHeight: 1.1, color: 'var(--text-primary)' }}
                  >
                    {PROCESS_STATES[stateIdx].label}
                  </motion.h2>
                </AnimatePresence>
                <AnimatePresence mode="wait">
                  <motion.p
                    key={`sub-${stateIdx}`}
                    initial={{ opacity: 0 }}
                    animate={{ opacity: 1 }}
                    exit={{ opacity: 0 }}
                    transition={{ duration: 0.24 }}
                    style={{ fontSize: 13, color: 'var(--text-secondary)' }}
                  >
                    {PROCESS_STATES[stateIdx].sub}
                  </motion.p>
                </AnimatePresence>
              </div>

              {/* Progress bar */}
              <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
                <div style={{ height: 1, background: 'var(--stroke)', borderRadius: 1, overflow: 'hidden' }}>
                  <motion.div
                    animate={{ width: `${progress}%` }}
                    transition={{ duration: 0.5, ease: EASE }}
                    style={{ height: '100%', background: 'var(--accent)', borderRadius: 1 }}
                  />
                </div>
                <div style={{ display: 'flex', justifyContent: 'space-between' }}>
                  <span style={{ fontSize: 11, color: 'var(--text-tertiary)', fontFamily: 'monospace' }}>
                    {Math.round(progress).toString().padStart(3, '0')}%
                  </span>
                  <span style={{ fontSize: 11, color: 'var(--text-tertiary)' }}>
                    {serverStage || 'Working…'}
                  </span>
                </div>
              </div>

              {/* Step list */}
              <div className="panel" style={{ padding: '2px 0' }}>
                {PROCESS_STATES.map((s, i) => {
                  const done = i < stateIdx
                  const active = i === stateIdx
                  return (
                    <div key={s.label} style={{
                      display: 'flex', alignItems: 'center', gap: 14,
                      padding: '11px 18px',
                      borderBottom: i < PROCESS_STATES.length - 1 ? '1px solid var(--stroke)' : 'none',
                    }}>
                      {/* Step dot */}
                      <div style={{
                        width: 18, height: 18, borderRadius: '50%', flexShrink: 0,
                        border: `1px solid ${active ? 'var(--accent)' : done ? 'transparent' : 'var(--stroke)'}`,
                        background: done ? 'var(--accent)' : active ? 'var(--accent-soft)' : 'transparent',
                        display: 'flex', alignItems: 'center', justifyContent: 'center',
                      }}>
                        {done && (
                          <svg width="8" height="8" viewBox="0 0 8 8" fill="none">
                            <path d="M1 4l2 2 4-4" stroke="var(--bg-primary)" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                          </svg>
                        )}
                      </div>

                      <span style={{
                        fontSize: 13,
                        fontWeight: active ? 500 : 400,
                        color: done ? 'var(--text-tertiary)' : active ? 'var(--text-primary)' : 'var(--text-tertiary)',
                      }}>
                        {s.label}
                      </span>

                      {active && (
                        <motion.span
                          animate={{ opacity: [1, 0.2, 1] }}
                          transition={{ duration: 1.4, repeat: Infinity }}
                          style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--accent)' }}
                        >
                          ●
                        </motion.span>
                      )}
                      {done && (
                        <span style={{ marginLeft: 'auto', fontSize: 11, color: 'var(--text-tertiary)' }}>
                          Done
                        </span>
                      )}
                    </div>
                  )
                })}
              </div>
            </motion.div>
          )}

          {/* ══════════════════════════════════════
              DONE — Cinematic video reveal
          ══════════════════════════════════════ */}
          {stage === 'done' && videoUrl && (
            <motion.div
              key="done"
              initial={{ opacity: 0, y: 10, scale: 0.994, filter: 'blur(6px)' }}
              animate={{ opacity: 1, y: 0, scale: 1, filter: 'blur(0px)' }}
              exit={{ opacity: 0 }}
              transition={{ duration: 0.42, ease: EASE }}
              style={{ width: '100%', maxWidth: 820, display: 'flex', flexDirection: 'column', gap: 20 }}
            >
              {/* Video */}
              <div className="panel" style={{ overflow: 'hidden', padding: 0, lineHeight: 0 }}>
                <video
                  src={videoUrl}
                  controls autoPlay loop playsInline
                  style={{ width: '100%', display: 'block', borderRadius: 14, background: '#000' }}
                />
              </div>

              {/* Controls — slide up */}
              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.22, duration: 0.32, ease: EASE }}
                style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}
              >
                <div style={{ display: 'flex', gap: 8 }}>
                  <a
                    id="download-btn"
                    href={`${API}/download/${jobId}`}
                    download
                    style={{
                      display: 'inline-flex', alignItems: 'center', gap: 6,
                      padding: '8px 18px', borderRadius: 8,
                      background: 'var(--accent-soft)',
                      border: '1px solid var(--accent)',
                      color: 'var(--accent)',
                      fontSize: 13, fontWeight: 500, textDecoration: 'none', letterSpacing: '0.01em',
                    }}
                  >
                    <svg width="12" height="12" viewBox="0 0 12 12" fill="none">
                      <path d="M6 1v7M3 5l3 3 3-3M1 11h10" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                    Download
                  </a>
                  <button
                    id="process-again-btn"
                    onClick={reset}
                    style={{
                      padding: '8px 18px', borderRadius: 8,
                      border: '1px solid var(--stroke)',
                      background: 'transparent',
                      color: 'var(--text-secondary)',
                      fontSize: 13, fontWeight: 500, cursor: 'pointer',
                    }}
                  >
                    Process another
                  </button>
                </div>

                <span style={{ fontSize: 12, color: 'var(--text-tertiary)' }}>
                  {PROFILES.find(p => p.key === profile)?.label} · H.264 MP4
                </span>
              </motion.div>
            </motion.div>
          )}

        </AnimatePresence>
      </main>

      <input
        ref={fileRef} type="file" accept="video/*"
        style={{ display: 'none' }}
        onChange={e => { if (e.target.files?.[0]) handleFile(e.target.files[0]) }}
      />
    </div>
  )
}

/* ── Spinner ── */
function Spinner() {
  return (
    <svg width="32" height="32" viewBox="0 0 32 32" fill="none">
      <circle cx="16" cy="16" r="13" stroke="var(--stroke)" strokeWidth="1.5" />
      <motion.circle
        cx="16" cy="16" r="13"
        stroke="var(--accent)"
        strokeWidth="1.5"
        strokeLinecap="round"
        strokeDasharray="30 52"
        animate={{ rotate: 360 }}
        transition={{ duration: 1.1, repeat: Infinity, ease: 'linear' }}
        style={{ originX: '16px', originY: '16px', transformBox: 'fill-box' }}
      />
    </svg>
  )
}
