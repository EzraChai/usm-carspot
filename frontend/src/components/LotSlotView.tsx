import {
  ArrowLeft,
  Car,
  CheckCircle2,
  Accessibility,
  ShieldAlert,
} from 'lucide-react';
import type { BayType, ParkingBay, ParkingLot } from '../data/mockParkingData';

interface LotSlotViewProps {
  lot: ParkingLot;
  onBack: () => void;
}

export default function LotSlotView({ lot, onBack }: LotSlotViewProps) {
  const total = lot.bays.length;
  const occupied = lot.bays.filter((b) => b.isOccupied).length;
  const available = total - occupied;

  const countByType = (type: BayType) => {
    const subset = lot.bays.filter((b) => b.type === type);
    const free = subset.filter((b) => !b.isOccupied).length;
    return { free, total: subset.length };
  };

  const general = countByType('general');
  const reserved = countByType('reserved');
  const oku = countByType('oku');

  const half = Math.ceil(lot.bays.length / 2);
  const topRow = lot.bays.slice(0, half);
  const bottomRow = lot.bays.slice(half);

  const renderBayCard = (bay: ParkingBay) => {
    const isFree = !bay.isOccupied;
    return (
      <div
        key={bay.id}
        className={`p-2.5 rounded-xl border text-center transition-all ${
          isFree
            ? 'bg-white border-[#2563EB] shadow-xs'
            : 'bg-slate-100 border-slate-200 opacity-75'
        }`}
      >
        <div className="text-xs font-bold text-slate-800">{bay.id}</div>
        <div className="my-2 flex justify-center">
          {isFree ? (
            <CheckCircle2 className="w-5 h-5 text-[#2563EB]" />
          ) : (
            <Car className="w-5 h-5 text-slate-400" />
          )}
        </div>
        <div
          className={`text-[11px] font-semibold ${
            isFree ? 'text-[#2563EB]' : 'text-slate-500'
          }`}
        >
          {isFree ? 'Available' : 'Occupied'}
        </div>
        <div className="mt-1.5 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-slate-100 text-slate-600">
          {bay.type}
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-5">
      <div>
        <button
          type="button"
          onClick={onBack}
          className="text-xs font-medium text-[#2563EB] hover:underline flex items-center gap-1 mb-1"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to campus map
        </button>
        <h2 className="text-2xl font-bold text-slate-900">{lot.name}</h2>
        <p className="text-xs text-slate-500">{lot.zone} · USM Main Campus</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-4 space-y-4">
          <div className="p-5 bg-white rounded-2xl border border-slate-200">
            <span className="text-xs font-semibold uppercase text-slate-400">
              Area Availability
            </span>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-4xl font-bold text-[#2563EB]">{available}</span>
              <span className="text-lg text-slate-400">/ {total}</span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              {available} bays available · {occupied} occupied
            </p>

            <div className="mt-5 pt-4 border-t border-slate-100 space-y-3 text-xs">
              <div className="flex justify-between items-center">
                <span className="text-slate-600 font-medium">General</span>
                <span className="font-bold text-slate-900">
                  {general.free} / {general.total}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-600 font-medium flex items-center gap-1">
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-600" /> Reserved
                </span>
                <span className="font-bold text-slate-900">
                  {reserved.free} / {reserved.total}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-600 font-medium flex items-center gap-1">
                  <Accessibility className="w-3.5 h-3.5 text-blue-600" /> OKU (accessible)
                </span>
                <span className="font-bold text-slate-900">
                  {oku.free} / {oku.total}
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-8 p-5 bg-white rounded-2xl border border-slate-200">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900 text-sm">
              Parking layout ({total} numbered bays)
            </h3>
          </div>

          <div className="grid grid-cols-4 sm:grid-cols-6 gap-2.5">
            {topRow.map(renderBayCard)}
          </div>

          <div className="my-4 py-2 px-4 rounded-lg bg-slate-100 text-[11px] font-semibold text-slate-500 flex justify-between tracking-wider">
            <span>→ ENTRY</span>
            <span>ONE-WAY DRIVE AISLE</span>
            <span>EXIT →</span>
          </div>

          <div className="grid grid-cols-4 sm:grid-cols-6 gap-2.5">
            {bottomRow.map(renderBayCard)}
          </div>
        </div>
      </div>
    </div>
  );
}