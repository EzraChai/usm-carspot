import { useState, useEffect, useCallback } from 'react';
import { INITIAL_LOTS, type BayType, type ParkingLot } from '../data/mockParkingData';

export type ConnectionMode = 'live' | 'sample' | 'disconnected';

const STALE_THRESHOLD_MS = 20000;
// Pause before re-subscribing after a clip finishes; the backend starts a
// fresh run of the same video for every new SSE subscriber.
const LOOP_RESUBSCRIBE_MS = 1000;

// Campus-map pin coordinates per location name (the API does not expose
// geo coordinates yet; falls back to the campus centre).
const LOT_COORDS: Record<string, [number, number]> = {
  'Indah Kembara': [5.35544, 100.29550],
};
const CAMPUS_CENTER: [number, number] = [5.3565, 100.3010];

interface BackendLocation {
  id: number;
  name: string;
  video: string;
  map: string;
}

type BayStatus = 'occupied' | 'empty' | 'unknown';

interface StatusResponse {
  bays: Record<string, BayStatus>;
  /** Bay categories from the admin registry (General / Staff / OKU). */
  bay_types?: Record<string, string>;
}

/** Admin registry type name -> UI bay type. */
function mapBayType(typeName?: string): BayType {
  switch ((typeName ?? '').toLowerCase()) {
    case 'staff':
      return 'staff';
    case 'oku':
      return 'reserved';
    default:
      return 'general';
  }
}

interface OccupancyEvent {
  bay: string;
  status: BayStatus;
  seconds: number;
}

/**
 * Stable UI id for a backend location. When the location matches a mock lot
 * by name (e.g. "Indah Kembara" -> "PA"), the mock id is kept so a page
 * opened on sample data keeps working the moment the live feed replaces it;
 * otherwise the numeric id is used. The numeric id stays on `backendId` so
 * `/lots/1`-style URLs keep resolving too.
 */
function stableLotId(location: BackendLocation, mockLot?: ParkingLot): string {
  return mockLot?.id ?? String(location.id);
}

export function useParkingFeed(apiBase = '') {
  const [lots, setLots] = useState<ParkingLot[]>(INITIAL_LOTS);
  const [lastUpdated, setLastUpdated] = useState<number>(() => Date.now());
  const [secondsAgo, setSecondsAgo] = useState(0);
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>('sample');
  // True until the locations + per-lot status snapshots have loaded; the
  // app shows a loading screen instead of flashing sample data first.
  const [loading, setLoading] = useState(true);

  const applyBayUpdate = useCallback(
    (lotId: string, bayId: string, isOccupied: boolean) => {
      setLots((prevLots) =>
        prevLots.map((lot) => {
          if (lot.id !== lotId) return lot;
          return {
            ...lot,
            bays: lot.bays.map((bay) =>
              bay.id === bayId ? { ...bay, isOccupied } : bay
            ),
          };
        })
      );
      setLastUpdated(Date.now());
    },
    []
  );

  useEffect(() => {
    let cancelled = false;
    const sources: EventSource[] = [];

    const closeAll = () => sources.splice(0).forEach((source) => source.close());

    const handleOccupancy = (lotId: string) => (event: MessageEvent) => {
      const payload = JSON.parse(event.data as string) as OccupancyEvent;
      applyBayUpdate(lotId, payload.bay, payload.status === 'occupied');
    };

    const subscribe = (location: BackendLocation, lotId: string) => {
      if (cancelled) return;
      const source = new EventSource(`${apiBase}/bays/${location.id}/events`);
      sources.push(source);

      source.addEventListener('hello', () => {
        setConnectionMode('live');
        setLastUpdated(Date.now());
      });
      source.addEventListener('initial', handleOccupancy(lotId));
      source.addEventListener('changed', handleOccupancy(lotId));
      source.addEventListener('done', () => {
        // Clip finished: loop the feed by re-subscribing, which starts a
        // fresh backend run of the same video.
        source.close();
        sources.splice(sources.indexOf(source), 1);
        if (!cancelled) {
          window.setTimeout(() => subscribe(location, lotId), LOOP_RESUBSCRIBE_MS);
        }
      });
      source.onerror = () => {
        // Network/backend hiccup: the browser retries the stream itself;
        // only flag the mode until it recovers.
        setConnectionMode('disconnected');
      };
    };

    (async () => {
      try {
        const response = await fetch(`${apiBase}/bays/locations`);
        if (!response.ok) throw new Error(`Status ${response.status}`);
        const { locations } = (await response.json()) as {
          locations: BackendLocation[];
        };
        if (cancelled || locations.length === 0) return;

        const realLots: ParkingLot[] = [];
        const lotIds = new Map<number, string>();
        for (const location of locations) {
          const mockLot = INITIAL_LOTS.find((lot) => lot.name === location.name);
          const statusResponse = await fetch(
            `${apiBase}/bays/${location.id}/status`
          );
          const { bays, bay_types: bayTypeNames } = (await statusResponse.json()) as StatusResponse;
          if (cancelled) return;
          const lotId = stableLotId(location, mockLot);
          lotIds.set(location.id, lotId);
          realLots.push({
            id: lotId,
            backendId: location.id,
            code: mockLot?.code ?? location.name.charAt(0) ?? 'P',
            name: location.name,
            zone: mockLot?.zone ?? 'Live feed',
            coords: mockLot?.coords ?? LOT_COORDS[location.name] ?? CAMPUS_CENTER,
            bays: Object.entries(bays).map(([bayId, status]) => ({
              id: bayId,
              type: mapBayType(bayTypeNames?.[bayId]),
              // 'unknown' (masked/ambiguous bays) renders as not occupied
              // but keeps its status so the layout can show it distinctly.
              isOccupied: status === 'occupied',
              status,
            })),
          });
        }
        setLots(realLots);
        setConnectionMode('live');

        for (const location of locations) {
          subscribe(location, lotIds.get(location.id) ?? String(location.id));
        }
      } catch {
        // Backend unreachable: keep the illustrative sample data.
        if (!cancelled) setConnectionMode('sample');
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();

    return () => {
      cancelled = true;
      closeAll();
    };
  }, [apiBase, applyBayUpdate]);

  useEffect(() => {
    const interval = setInterval(() => {
      setSecondsAgo(Math.floor((Date.now() - lastUpdated) / 1000));
    }, 1000);
    return () => clearInterval(interval);
  }, [lastUpdated]);

  const isStale = Date.now() - lastUpdated > STALE_THRESHOLD_MS;

  return {
    lots,
    secondsAgo,
    isStale,
    connectionMode,
    loading,
  };
}
