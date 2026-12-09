import { Link } from "react-router-dom";
import {
  ArrowLeft,
  Car,
  CheckCircle2,
  Accessibility,
  ShieldAlert,
  EyeOff,
} from "lucide-react";
import type { BayType, ParkingBay, ParkingLot } from "../data/mockParkingData";

interface LotSlotViewProps {
  lot: ParkingLot;
}

/** Row order of the physical lot, top to bottom: B, then A, then L. */
const ROW_ORDER = ["B", "A", "L"];

function rowPrefix(bayId: string): string {
  return bayId.match(/^[A-Za-z]+/)?.[0] ?? "#";
}

function rowSortKey(prefix: string): [number, string] {
  const index = ROW_ORDER.indexOf(prefix);
  return [index === -1 ? ROW_ORDER.length : index, prefix];
}

function bayNumber(bayId: string): number {
  return Number(bayId.match(/\d+$/)?.[0] ?? 0);
}

function groupBaysByRow(bays: ParkingBay[]): [string, ParkingBay[]][] {
  const groups = new Map<string, ParkingBay[]>();
  for (const bay of bays) {
    const prefix = rowPrefix(bay.id);
    const group = groups.get(prefix) ?? [];
    group.push(bay);
    groups.set(prefix, group);
  }
  return [...groups.entries()]
    .sort((a, b) => {
      const [ai, ak] = rowSortKey(a[0]);
      const [bi, bk] = rowSortKey(b[0]);
      return ai - bi || ak.localeCompare(bk);
    })
    .map(([prefix, group]) => [
      prefix,
      group.sort((x, y) => bayNumber(x.id) - bayNumber(y.id)),
    ]);
}

function Aisle() {
  return (
    <div className="my-4 py-2 px-4 rounded-lg bg-slate-100 text-[11px] font-semibold text-slate-500 flex justify-between tracking-wider">
      <span>ONE-WAY DRIVE AISLE</span>
    </div>
  );
}

export default function LotSlotView({ lot }: LotSlotViewProps) {
  const known = lot.bays.filter((b) => b.status !== "unknown");
  const occupied = lot.bays.filter((b) => b.isOccupied).length;
  const unknown = lot.bays.length - known.length;
  const available = known.filter((b) => !b.isOccupied).length;
  const total = lot.bays.length;

  const countByType = (type: BayType) => {
    const subset = known.filter((b) => b.type === type);
    const free = subset.filter((b) => !b.isOccupied).length;
    return { free, total: subset.length };
  };

  const general = countByType("general");
  const reserved = countByType("reserved");
  const oku = countByType("oku");

  const rows = groupBaysByRow(lot.bays);

  const renderBayCard = (bay: ParkingBay) => {
    const isUnknown = bay.status === "unknown";
    const isFree = !bay.isOccupied && !isUnknown;
    return (
      <div
        key={bay.id}
        title={
          isUnknown ? "Camera view obstructed - status unknown" : undefined
        }
        className={`p-2.5 rounded-xl border text-center transition-all flex-1 min-w-0 ${
          isUnknown
            ? "bg-slate-50 border-dashed border-slate-300"
            : isFree
              ? "bg-white border-[#0B6E4F] shadow-xs"
              : "bg-slate-100 border-slate-200 opacity-75"
        }`}
      >
        <div className="text-xs font-bold text-slate-800">{bay.id}</div>
        <div className="my-2 flex justify-center">
          {isUnknown ? (
            <EyeOff className="w-5 h-5 text-slate-400" />
          ) : isFree ? (
            <CheckCircle2 className="w-5 h-5 text-[#0B6E4F]" />
          ) : (
            <Car className="w-5 h-5 text-slate-400" />
          )}
        </div>
        <div
          className={`text-[11px] font-semibold truncate ${
            isUnknown
              ? "text-slate-400"
              : isFree
                ? "text-[#0B6E4F]"
                : "text-slate-500"
          }`}
        >
          {isUnknown ? "Unknown" : isFree ? "Available" : "Occupied"}
        </div>
        <div className="mt-1.5 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded bg-slate-100 text-slate-600 truncate">
          {bay.type}
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-5">
      <div>
        <Link
          to="/"
          className="text-xs font-medium text-[#0B6E4F] hover:underline flex items-center gap-1 mb-1"
        >
          <ArrowLeft className="w-3.5 h-3.5" /> Back to campus map
        </Link>
        <h2 className="text-2xl font-bold text-slate-900">{lot.name}</h2>
        <p className="text-xs text-slate-500">{lot.zone} · USM Main Campus</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div className="lg:col-span-3 space-y-4">
          <div className="p-5 bg-white rounded-2xl border border-slate-200">
            <span className="text-xs font-semibold uppercase text-slate-400">
              Area Availability
            </span>
            <div className="mt-1 flex items-baseline gap-2">
              <span className="text-4xl font-bold text-[#0B6E4F]">
                {available}
              </span>
              <span className="text-lg text-slate-400">/ {total}</span>
            </div>
            <p className="text-xs text-slate-500 mt-1">
              {available} bays available · {occupied} occupied
              {unknown > 0 ? ` · ${unknown} unknown (view obstructed)` : ""}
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
                  <ShieldAlert className="w-3.5 h-3.5 text-amber-600" />{" "}
                  Reserved
                </span>
                <span className="font-bold text-slate-900">
                  {reserved.free} / {reserved.total}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-600 font-medium flex items-center gap-1">
                  <Accessibility className="w-3.5 h-3.5 text-blue-600" /> OKU
                  (accessible)
                </span>
                <span className="font-bold text-slate-900">
                  {oku.free} / {oku.total}
                </span>
              </div>
            </div>
          </div>
        </div>

        <div className="lg:col-span-9 p-5 bg-white rounded-2xl border border-slate-200">
          <div className="flex items-center justify-between mb-4">
            <h3 className="font-semibold text-slate-900 text-sm">
              Parking layout
            </h3>
          </div>

          {/* Physical layout, top to bottom: drive aisle, B row, A row,
              drive aisle, L row. Bay 01 of each row starts at the right. */}
          <Aisle />
          {rows.map(([prefix, group], index) => {
            const previous = index > 0 ? rows[index - 1][0] : undefined;
            const aisleBetween = previous === "A" && prefix === "L";
            return (
              <div key={prefix}>
                {aisleBetween && <Aisle />}
                {/* One line per row, numbered from the right; bay cards
                    flex to share the row so the row never overflows. */}
                <div className="flex flex-row-reverse flex-nowrap my-2.5 gap-2.5">
                  {group.map((bay) => renderBayCard(bay))}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
