export type BayType = 'general' | 'reserved' | 'oku' | 'unclassified';
export type BayStatus = 'occupied' | 'empty' | 'unknown';

export interface ParkingBay {
  id: string;
  type: BayType;
  status: BayStatus;
}

export interface ParkingLot {
  id: string;
  locationId: number;
  code: string;
  name: string;
  zone: string;
  coords?: [number, number];
  bays: ParkingBay[];
}

export const USM_CENTER: [number, number] = [5.3565, 100.301];

export const USM_BOUNDS: [[number, number], [number, number]] = [
  [5.348, 100.29],
  [5.365, 100.312],
];

export const LOCATION_COORDINATES: Record<string, [number, number]> = {
  'indah kembara': [5.3582, 100.2952],
};
