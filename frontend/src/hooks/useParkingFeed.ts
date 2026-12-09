import { useState, useEffect, useCallback } from 'react';
import {
  LOCATION_COORDINATES,
  type BayStatus,
  type BayType,
  type ParkingBay,
  type ParkingLot,
} from '../data/parkingData';

export type ConnectionMode = 'connecting' | 'live' | 'disconnected';

const STALE_THRESHOLD_MS = 20000;

interface ApiLocation {
  id: number;
  name: string;
  zone_name: string;
  bay_types: Record<string, unknown>;
}

interface LocationStatus {
  location: ApiLocation;
  bays: ParkingBay[] | null;
  error: string | null;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function parseLocations(payload: unknown): ApiLocation[] {
  if (!isRecord(payload) || !Array.isArray(payload.locations)) {
    throw new Error('The backend returned an invalid locations response.');
  }

  return payload.locations.map((item): ApiLocation => {
    if (
      !isRecord(item) ||
      typeof item.id !== 'number' ||
      !Number.isInteger(item.id) ||
      typeof item.name !== 'string' ||
      typeof item.zone_name !== 'string'
    ) {
      throw new Error('The backend returned an invalid parking location.');
    }

    return {
      id: item.id,
      name: item.name,
      zone_name: item.zone_name,
      bay_types: isRecord(item.bay_types) ? item.bay_types : {},
    };
  });
}

function parseBayType(value: unknown): BayType {
  if (value === 'general' || value === 'reserved' || value === 'oku') {
    return value;
  }
  return 'unclassified';
}

function parseBayStatus(value: unknown): BayStatus {
  if (value === 'occupied' || value === 'empty') {
    return value;
  }
  return 'unknown';
}

function parseBaySnapshot(payload: unknown, location: ApiLocation): ParkingBay[] {
  if (!isRecord(payload) || !isRecord(payload.bays)) {
    throw new Error('The backend returned an invalid bay status response.');
  }

  return Object.entries(payload.bays).map(([id, status]) => ({
    id,
    status: parseBayStatus(status),
    type: parseBayType(location.bay_types[id]),
  }));
}

async function getRequestError(response: Response): Promise<string> {
  const body = await response.text();
  if (body) {
    try {
      const payload: unknown = JSON.parse(body);
      if (isRecord(payload) && typeof payload.detail === 'string') {
        return payload.detail;
      }
    } catch (error) {
      if (!(error instanceof SyntaxError)) {
        throw error;
      }
    }
  }
  return `Request failed with HTTP ${response.status}.`;
}

export function useParkingFeed() {
  const [lots, setLots] = useState<ParkingLot[]>([]);
  const [lastUpdated, setLastUpdated] = useState<number | null>(null);
  const [secondsAgo, setSecondsAgo] = useState<number>(0);
  const [connectionMode, setConnectionMode] =
    useState<ConnectionMode>('connecting');
  const [error, setError] = useState<string | null>(null);

  const applyBayUpdate = useCallback(
    (locationId: number, bayId: string, status: BayStatus) => {
      setLots((currentLots) =>
        currentLots.map((lot) =>
          lot.locationId !== locationId
            ? lot
            : {
                ...lot,
                bays: lot.bays.map((bay) =>
                  bay.id === bayId ? { ...bay, status } : bay
                ),
              }
        )
      );
      setLastUpdated(Date.now());
    },
    []
  );

  useEffect(() => {
    let cancelled = false;
    const sources: EventSource[] = [];

    const loadLiveData = async () => {
      setConnectionMode('connecting');
      setError(null);

      try {
        const locationsResponse = await fetch('/bays/locations');
        if (!locationsResponse.ok) {
          throw new Error(await getRequestError(locationsResponse));
        }

        const locations = parseLocations(await locationsResponse.json());
        if (locations.length === 0) {
          throw new Error('The backend has no parking locations configured.');
        }

        const statusResults: LocationStatus[] = await Promise.all(
          locations.map(async (location) => {
            try {
              const response = await fetch(`/bays/${location.id}/status`);
              if (!response.ok) {
                throw new Error(await getRequestError(response));
              }

              return {
                location,
                bays: parseBaySnapshot(await response.json(), location),
                error: null,
              };
            } catch (statusError) {
              return {
                location,
                bays: null,
                error:
                  statusError instanceof Error
                    ? statusError.message
                    : 'Unexpected error loading bay status.',
              };
            }
          })
        );

        if (cancelled) return;

        const availableStatuses = statusResults.filter(
          (result): result is LocationStatus & { bays: ParkingBay[] } =>
            result.bays !== null
        );
        if (availableStatuses.length === 0) {
          throw new Error(
            statusResults
              .map((result) => `${result.location.name}: ${result.error}`)
              .join(' ')
          );
        }

        setLots(
          availableStatuses.map(({ location, bays }) => ({
            id: String(location.id),
            locationId: location.id,
            code: String(location.id),
            name: location.name,
            zone: location.zone_name,
            coords: LOCATION_COORDINATES[location.name.trim().toLowerCase()],
            bays,
          }))
        );
        setLastUpdated(Date.now());

        const failedStatuses = statusResults.filter(
          (result) => result.bays === null
        );
        if (failedStatuses.length > 0) {
          setError(
            `Live status unavailable for ${failedStatuses
              .map((result) => `${result.location.name}: ${result.error}`)
              .join('; ')}`
          );
        }

        for (const { location } of availableStatuses) {
          const source = new EventSource(`/bays/${location.id}/events`);
          sources.push(source);
          source.onopen = () => {
            if (!cancelled) setConnectionMode('live');
          };

          const handleBayEvent = (event: Event) => {
            if (!(event instanceof MessageEvent)) return;
            try {
              const payload: unknown = JSON.parse(event.data);
              if (
                !isRecord(payload) ||
                typeof payload.bay !== 'string' ||
                (payload.status !== 'occupied' && payload.status !== 'empty')
              ) {
                throw new Error('The backend sent an invalid bay update.');
              }
              applyBayUpdate(
                location.id,
                payload.bay,
                parseBayStatus(payload.status)
              );
            } catch (eventError) {
              if (!cancelled) {
                setError(
                  eventError instanceof Error
                    ? eventError.message
                    : 'Could not read a live bay update.'
                );
              }
            }
          };

          source.addEventListener('initial', handleBayEvent);
          source.addEventListener('changed', handleBayEvent);
          source.addEventListener('done', () => {
            if (!cancelled) setConnectionMode('connecting');
          });
          source.addEventListener('error', (event: Event) => {
            if (cancelled) return;
            setConnectionMode('disconnected');
            if (event instanceof MessageEvent && event.data) {
              try {
                const payload: unknown = JSON.parse(event.data);
                const detail =
                  isRecord(payload) && typeof payload.detail === 'string'
                    ? payload.detail
                    : 'The backend reported a live feed error.';
                setError(`${location.name}: ${detail}`);
              } catch (eventError) {
                setError(
                  eventError instanceof Error
                    ? eventError.message
                    : `${location.name}: invalid live feed error.`
                );
              }
            } else {
              setError(`Live feed disconnected for ${location.name}; reconnecting.`);
            }
          });
        }
      } catch (loadError) {
        if (cancelled) return;
        setLots([]);
        setConnectionMode('disconnected');
        setError(
          loadError instanceof Error
            ? loadError.message
            : 'Could not load live parking data.'
        );
      }
    };

    void loadLiveData();
    return () => {
      cancelled = true;
      sources.forEach((source) => source.close());
    };
  }, [applyBayUpdate]);

  useEffect(() => {
    const interval = setInterval(() => {
      setSecondsAgo(
        lastUpdated === null
          ? 0
          : Math.floor((Date.now() - lastUpdated) / 1000)
      );
    }, 1000);
    return () => clearInterval(interval);
  }, [lastUpdated]);

  const isStale =
    lastUpdated === null || Date.now() - lastUpdated > STALE_THRESHOLD_MS;

  return {
    lots,
    secondsAgo,
    isStale,
    connectionMode,
    error,
  };
}
