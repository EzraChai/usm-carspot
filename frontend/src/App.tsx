import { useEffect, useState } from 'react'
import { LocationBoard, type LocationInfo } from './LocationBoard'
import './App.css'

function App() {
  const [locations, setLocations] = useState<LocationInfo[]>([])
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    fetch('/bays/locations')
      .then((response) => {
        if (!response.ok) {
          throw new Error(`Status ${response.status}`)
        }
        return response.json() as Promise<{ locations: LocationInfo[] }>
      })
      .then((data) => setLocations(data.locations))
      .catch((err: Error) => setError(err.message))
  }, [])

  return (
    <main className="app">
      <header className="app-header">
        <h1>USM CarSpot</h1>
      </header>

      {error && <p className="error">Could not load locations: {error}</p>}
      {locations.length === 0 && !error && (
        <p className="placeholder">No parking locations configured.</p>
      )}

      <div className="locations">
        {locations.map((location) => (
          <LocationBoard key={location.id} location={location} />
        ))}
      </div>
    </main>
  )
}

export default App
