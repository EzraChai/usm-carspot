export type BayType = 'general' | 'staff' | 'reserved';
/** Live occupancy status from the backend; sample data has no status. */
export type BayStatus = 'occupied' | 'empty' | 'unknown';

export interface ParkingBay {
  id: string;
  type: BayType;
  isOccupied: boolean;
  /** Backend status when this bay comes from the live feed. */
  status?: BayStatus;
}

export interface ParkingLot {
  id: string;
  code: string;
  name: string;
  zone: string;
  coords: [number, number];
  bays: ParkingBay[];
  /** Numeric backend location id, when this lot is backed by the live API. */
  backendId?: number;
}

export const USM_CENTER: [number, number] = [5.3565, 100.3010];

export const USM_BOUNDS: [[number, number], [number, number]] = [
  [5.3480, 100.2900],
  [5.3650, 100.3120],
];

const makeBays = (
  prefix: string,
  total: number,
  occupiedSet: Set<number>,
  staffIndices: number[] = [],
  reservedIndices: number[] = []
): ParkingBay[] =>
  Array.from({ length: total }, (_, idx) => {
    const num = idx + 1;
    const id = `${prefix}${String(num).padStart(2, '0')}`;
    let type: BayType = 'general';
    if (staffIndices.includes(num)) type = 'staff';
    if (reservedIndices.includes(num)) type = 'reserved';

    return {
      id,
      type,
      isOccupied: occupiedSet.has(num),
    };
  });

export const INITIAL_LOTS: ParkingLot[] = [
  {
    id: 'PA',
    code: 'A',
    name: 'Indah Kembara',
    zone: 'Academic zone',
    coords: [5.35544, 100.29550],
    bays: makeBays(
      'A',
      24,
      new Set([2, 4, 5, 7, 9, 10, 11, 13, 15, 17, 18, 21]),
      [19, 20, 21, 22],
      [23, 24]
    ),
  },
  {
    id: 'PB',
    code: 'B',
    name: 'School of Industrial Technology',
    zone: 'Green corridor',
    coords: [5.3574, 100.3052],
    bays: makeBays(
      'B',
      16,
      new Set([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13]),
      [14, 15],
      [16]
    ),
  },
  {
    id: 'PC',
    code: 'C',
    name: 'Al-Malik Khalid Mosque',
    zone: 'Campus edge',
    coords: [5.3547, 100.3058],
    bays: makeBays(
      'C',
      12,
      new Set([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]),
      [10, 11],
      [12]
    ),
  },
  {
    id: 'PD',
    code: 'D',
    name: 'DTSP / Main Hall',
    zone: 'Central campus',
    coords: [5.3552, 100.3015],
    bays: makeBays(
      'D',
      20,
      new Set([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12]),
      [17, 18],
      [19, 20]
    ),
  },
];