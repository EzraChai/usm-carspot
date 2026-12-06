import { useEffect, useState } from 'react'
import './App.css'

type BayStatus = 'occupied' | 'empty' | 'waiting'
type ConnectionState = 'connecting' | 'live' | 'closed'

export interface LocationInfo {
  id: number
  name: string
  video: string
  map: string
}

interface BayEvent {
  event: string
  bay?: string
  status?: string
  seconds?: number
  bays?: string[]
  detail?: string
}

interface BaySnapshot {
  bays: Record<string, string>
}

interface LogEntry {
  bay: string
  status: string
  seconds: number
}

const EVENT_TYPES = ['hello', 'initial', 'changed', 'done', 'error']

export function LocationBoard({ location }: { location: LocationInfo }) {
  const [bays, setBays] = useState<string[]>([])
  const [statuses, setStatuses] = useState<Record<string, BayStatus>>({})
  const [log, setLog] = useState<LogEntry[]>([])
  const [state, setState] = useState<ConnectionState>('connecting')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    let source: EventSource | null = null

    const handleEvent = (bayEvent: BayEvent) => {
      if (bayEvent.bays) {
        setBays(bayEvent.bays)
      }
      if (bayEvent.bay && bayEvent.status) {
        const { bay, status, seconds, event } = bayEvent
        setStatuses((prev) => {
          if (event === 'initial' && prev[bay] && prev[bay] !== 'waiting') {
            return prev
          }
          return { ...prev, [bay]: status as BayStatus }
        })
        setLog((prev) =>
          [{ bay, status, seconds: seconds ?? 0 }, ...prev].slice(0, 20),
        )
      }
      if (bayEvent.event === 'done' || bayEvent.event === 'error') {
        if (bayEvent.detail) {
          setError(bayEvent.detail)
        }
        source?.close()
        setState('closed')
      }
    }

    const connectStream = () => {
      if (cancelled) return
      source = new EventSource(`/bays/${location.id}/events`)
      source.onopen = () => setState('live')
      source.onerror = () => {
        setState((current) => (current === 'closed' ? current : 'connecting'))
      }
      for (const type of EVENT_TYPES) {
        source.addEventListener(type, (event) => {
          handleEvent(JSON.parse((event as MessageEvent<string>).data))
        })
      }
    }

    fetch(`/bays/${location.id}/status`)
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return response.json() as Promise<BaySnapshot>
      })
      .then((snapshot) => {
        if (cancelled) return
        setBays(Object.keys(snapshot.bays))
        setStatuses(
          Object.fromEntries(
            Object.entries(snapshot.bays).map(([bay, status]) => [
              bay,
              (status === 'unknown' ? 'waiting' : status) as BayStatus,
            ]),
          ),
        )
        connectStream()
      })
      .catch(() => connectStream())

    return () => {
      cancelled = true
      source?.close()
    }
  }, [location.id])

  return (
    <section className="location">
      <header className="app-header">
        <h2>{location.name}</h2>
        <span className={`badge ${state}`}>{state}</span>
      </header>

      <div className="bays" aria-label={`Parking bays at ${location.name}`}>
        {bays.map((bay) => (
          <div key={bay} className={`bay ${statuses[bay] ?? 'waiting'}`}>
            <span className="bay-id">{bay}</span>
            <span className="bay-status">{statuses[bay] ?? 'waiting'}</span>
          </div>
        ))}
        {bays.length === 0 && (
          <p className="placeholder">Waiting for the first occupancy events…</p>
        )}
      </div>

      {error && <p className="error">{error}</p>}

      <div className="log" aria-label={`Event log for ${location.name}`}>
        <h3>Events</h3>
        {log.length === 0 ? (
          <p className="placeholder">No confirmed changes yet.</p>
        ) : (
          <ul>
            {log.map((entry, index) => (
              <li key={`${entry.bay}-${entry.seconds}-${index}`}>
                <span className="log-time">{entry.seconds}s</span>
                <span className="log-bay">{entry.bay}</span>
                <span className={`log-status ${entry.status}`}>{entry.status}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  )
}
