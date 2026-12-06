import { useState, useEffect, useCallback } from 'react';
import { INITIAL_LOTS, type ParkingLot } from '../data/mockParkingData';

export type ConnectionMode = 'live' | 'sample' | 'disconnected';

const STALE_THRESHOLD_MS = 20000;

export function useParkingFeed(wsUrl = 'ws://localhost:8000/ws/occupancy') {
  const [lots, setLots] = useState<ParkingLot[]>(INITIAL_LOTS);
  const [lastUpdated, setLastUpdated] = useState<number>(() => Date.now());
  const [secondsAgo, setSecondsAgo] = useState<number>(0);
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>('sample');

  const applyBayUpdate = useCallback(
    (
      lotId: string,
      bayId: string,
      isOccupied: boolean,
      timestamp?: string | number
    ) => {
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
      setLastUpdated(timestamp ? new Date(timestamp).getTime() : Date.now());
    },
    []
  );

  useEffect(() => {
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => setConnectionMode('live');
      ws.onmessage = (event: MessageEvent) => {
        const msg = JSON.parse(event.data);
        if (msg.event === 'bay_status_update') {
          applyBayUpdate(msg.lot_id, msg.bay_id, msg.is_occupied, msg.updated_at);
        } else if (msg.event === 'heartbeat') {
          setLastUpdated(Date.now());
        }
      };
      ws.onerror = () => setConnectionMode('sample');
      ws.onclose = () => {
        setConnectionMode((prev) => (prev === 'live' ? 'disconnected' : 'sample'));
      };
    } catch {
      setConnectionMode('sample');
    }
    return () => {
      if (ws) ws.close();
    };
  }, [wsUrl, applyBayUpdate]);

  useEffect(() => {
    const interval = setInterval(() => {
      setSecondsAgo(Math.floor((Date.now() - lastUpdated) / 1000));
    }, 1000);
    return () => clearInterval(interval);
  }, [lastUpdated]);

  const simulateRandomToggle = () => {
    const targetLot = lots[0];
    const randomBay =
      targetLot.bays[Math.floor(Math.random() * targetLot.bays.length)];
    applyBayUpdate(targetLot.id, randomBay.id, !randomBay.isOccupied, Date.now());
  };

  const isStale = Date.now() - lastUpdated > STALE_THRESHOLD_MS;

  return {
    lots,
    secondsAgo,
    isStale,
    connectionMode,
    simulateRandomToggle,
  };
}