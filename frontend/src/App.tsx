import { useState, useEffect } from 'react'
import { useQuery } from '@tanstack/react-query'
import { submitCollection, getStatus, getItinerary } from './api'
import type { Itinerary } from './api'
import './App.css'

type View = 'home' | 'loading' | 'itinerary'

const STEPS = ['Fetching videos', 'Extracting transcripts', 'Generating itinerary']

function statusToStep(status: string): number {
  if (status === 'pending') return 0
  if (status === 'processing') return 1
  if (status === 'done') return 3
  return 0
}

export default function App() {
  const [view, setView] = useState<View>('home')
  const [collectionId, setCollectionId] = useState<number | null>(null)
  const [url, setUrl] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [submitError, setSubmitError] = useState<string | null>(null)

  // Poll status while on loading view
  const { data: statusData } = useQuery({
    queryKey: ['status', collectionId],
    queryFn: () => getStatus(collectionId!),
    enabled: view === 'loading' && collectionId != null,
    refetchInterval: (query) => {
      const s = query.state.data?.status
      return s === 'done' || s === 'error' ? false : 2000
    },
  })

  // Fetch itinerary once done
  const { data: itinerary } = useQuery({
    queryKey: ['itinerary', collectionId],
    queryFn: () => getItinerary(collectionId!),
    enabled: statusData?.status === 'done',
  })

  // Transition to itinerary view when ready
  if (view === 'loading' && itinerary) {
    setView('itinerary')
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    setSubmitError(null)
    setSubmitting(true)
    try {
      const result = await submitCollection(url)
      setCollectionId(result.id)
      setView('loading')
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Something went wrong'
      setSubmitError(msg)
    } finally {
      setSubmitting(false)
    }
  }

  if (view === 'home') {
    return <HomeView url={url} setUrl={setUrl} onSubmit={handleSubmit} submitting={submitting} error={submitError} />
  }

  if (view === 'loading') {
    const step = statusToStep(statusData?.status ?? 'pending')
    const hasError = statusData?.status === 'error'
    return <LoadingView step={step} error={hasError ? (statusData?.error ?? 'Processing failed') : null} videoCount={statusData?.video_count ?? 0} />
  }

  return <ItineraryView itinerary={itinerary!} />
}

// ---- Home ----

function HomeView({
  url, setUrl, onSubmit, submitting, error
}: {
  url: string
  setUrl: (v: string) => void
  onSubmit: (e: React.FormEvent) => void
  submitting: boolean
  error: string | null
}) {
  return (
    <main className="home">
      <h1>Turn your saved videos into a trip</h1>
      <p className="subtitle">Paste a public TikTok collection or Instagram profile link. We'll read the videos and build your personalised itinerary.</p>
      <form onSubmit={onSubmit} className="url-form">
        <input
          type="url"
          placeholder="https://www.tiktok.com/@user/collection/..."
          value={url}
          onChange={e => setUrl(e.target.value)}
          required
          className="url-input"
        />
        <button type="submit" disabled={submitting} className="btn-primary">
          {submitting ? 'Submitting...' : 'Generate Itinerary'}
        </button>
      </form>
      {error && <p className="error">{error}</p>}
    </main>
  )
}

// ---- Loading ----

// Target progress % for each step — bar creeps toward ceiling, never exceeds it
const STEP_CEILING = [25, 70, 90, 100]

function LoadingView({ step, error, videoCount }: { step: number; error: string | null; videoCount: number }) {
  const ceiling = STEP_CEILING[Math.min(step, STEP_CEILING.length - 1)]
  const [pct, setPct] = useState(0)

  useEffect(() => {
    const id = setInterval(() => {
      setPct((prev: number) => {
        const gap = ceiling - prev
        if (gap <= 0.1) return prev
        return prev + Math.max(gap * 0.04, 0.3)
      })
    }, 400)
    return () => clearInterval(id)
  }, [ceiling])

  const estSecs = videoCount > 0 ? videoCount * 5 : null
  const estLabel = estSecs
    ? estSecs >= 60
      ? `~${Math.ceil(estSecs / 60)} min`
      : `~${estSecs}s`
    : null

  return (
    <main className="loading">
      <h2>{error ? 'Something went wrong' : 'Building your itinerary...'}</h2>
      {error
        ? <p className="error">{error}</p>
        : (
          <>
            <div className="progress-track">
              <div className="progress-fill" style={{ width: `${pct}%` }} />
            </div>
            <p className="progress-label">
              {Math.round(pct)}%{step === 1 && estLabel ? ` — ${estLabel} estimated` : ''}
            </p>
            <ul className="steps">
              {STEPS.map((label, i) => (
                <li key={label} className={`step ${i < step ? 'done' : i === step ? 'active' : 'pending'}`}>
                  <span className="step-icon">{i < step ? '✓' : i === step ? '⟳' : '○'}</span>
                  {label}
                  {i === 0 && videoCount > 0 && ` (${videoCount} found)`}
                </li>
              ))}
            </ul>
          </>
        )
      }
    </main>
  )
}

// ---- Itinerary ----

function ItineraryView({ itinerary }: { itinerary: Itinerary }) {
  const [activeDay, setActiveDay] = useState(0)
  const [openCategory, setOpenCategory] = useState<string | null>(null)

  const day = itinerary.days[activeDay]
  const categories = [
    { key: 'restaurants', label: 'Restaurants' },
    { key: 'activities', label: 'Activities' },
    { key: 'neighborhoods', label: 'Neighborhoods' },
    { key: 'stays', label: 'Stays' },
  ] as const

  return (
    <main className="itinerary">
      <header className="itin-header">
        <h1>{itinerary.destination}</h1>
        <p className="itin-sub">Your personalised itinerary based on your saved videos</p>
      </header>

      {/* Day tabs */}
      <div className="day-tabs">
        {itinerary.days.map((d, i) => (
          <button
            key={d.day}
            className={`day-tab ${i === activeDay ? 'active' : ''}`}
            onClick={() => setActiveDay(i)}
          >
            Day {d.day}
          </button>
        ))}
      </div>

      {/* Day content */}
      <section className="day-content">
        <h2 className="day-theme">{day.theme}</h2>
        <div className="slots">
          {day.slots.map((slot, i) => (
            <div key={i} className={`slot slot-${slot.type}`}>
              <span className="slot-time">{slot.time}</span>
              <div className="slot-body">
                <strong>{slot.place}</strong>
                <p className="slot-why">{slot.why}</p>
              </div>
              <span className="slot-badge">{slot.type}</span>
            </div>
          ))}
        </div>
      </section>

      {/* Category panels */}
      <section className="categories">
        <h2>Quick Reference</h2>
        {categories.map(({ key, label }) => {
          const items = itinerary.categories[key]
          if (!items?.length) return null
          const isOpen = openCategory === key
          return (
            <div key={key} className="category-panel">
              <button className="category-toggle" onClick={() => setOpenCategory(isOpen ? null : key)}>
                {label} ({items.length}) <span>{isOpen ? '▲' : '▼'}</span>
              </button>
              {isOpen && (
                <ul className="category-list">
                  {items.map((item, i) => (
                    <li key={i}>
                      <strong>{item.name}</strong>
                      <span className="item-why"> — {item.why}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )
        })}
      </section>
    </main>
  )
}
