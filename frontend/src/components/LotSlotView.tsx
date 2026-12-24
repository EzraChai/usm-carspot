import { useState } from "react";
import {
  Briefcase,
  Car,
  CheckCircle2,
  Bookmark,
  ArrowRight,
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  EyeOff,
  Flag,
  MousePointerClick,
} from "lucide-react";
import type { BayType, ParkingBay, ParkingLot } from "../data/mockParkingData";
import ComplaintModal from "./ComplaintModal";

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

function Aisle({
  entrance = false,
  returnLane = false,
}: {
  entrance?: boolean;
  returnLane?: boolean;
}) {
  return (
    <div
      className={`flex min-h-12 items-center gap-2 border-y border-slate-200 bg-white px-4 py-2 text-[11px] font-semibold tracking-wider text-slate-500 ${
        entrance ? "-ml-12 w-[calc(100%+3rem)]" : ""
      }`}
    >
      {entrance && (
        <span
          className="inline-flex shrink-0 items-center gap-1.5 border-l-4 border-emerald-700 py-1 pl-2.5 pr-1 text-[11px] font-extrabold tracking-wider text-emerald-800"
          role="img"
          aria-label="Entrance, traffic moves right"
          title="Entrance"
        >
          <ArrowRight className="h-6 w-6 stroke-[2.5]" aria-hidden="true" />
          <span>ENTRANCE</span>
        </span>
      )}
      {returnLane && (
        <ArrowLeft
          className="h-6 w-6 shrink-0 text-slate-400"
          aria-hidden="true"
        />
      )}
      <span>ONE-WAY DRIVE AISLE</span>
    </div>
  );
}

export default function LotSlotView({ lot }: LotSlotViewProps) {
  const [reporting, setReporting] = useState(false);
  const [selectedBay, setSelectedBay] = useState<ParkingBay | null>(null);
  const [submittedComplaint, setSubmittedComplaint] = useState<number | null>(
    null,
  );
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
  const staff = countByType("staff");
  const oku = countByType("oku");

  const rows = groupBaysByRow(lot.bays);

  const renderBayCard = (bay: ParkingBay) => {
    const isUnknown = bay.status === "unknown";
    const isFree = !bay.isOccupied && !isUnknown;
    const isStaff = bay.type === "staff";
    return (
      <button
        key={bay.id}
        type="button"
        disabled={!reporting}
        aria-pressed={selectedBay?.id === bay.id}
        onClick={() => {
          if (reporting) setSelectedBay(bay);
        }}
        title={
          isUnknown ? "Camera view obstructed - status unknown" : undefined
        }
        className={`p-2.5 rounded-xl border text-center transition-all flex-[1_0_5rem] min-w-0 appearance-none ${
          isUnknown
            ? "bg-slate-50 border-dashed border-slate-300"
            : isStaff
              ? `bg-yellow-100 border-2 ${
                  isFree ? "border-emerald-600 shadow-xs" : "border-rose-500"
                }`
              : isFree
                ? "bg-emerald-100 border-2 border-emerald-600 shadow-xs"
                : "bg-rose-100 border-2 border-rose-500"
        } ${
          reporting
            ? "cursor-pointer ring-2 ring-amber-300 ring-offset-1 hover:ring-4 hover:ring-amber-500 focus-visible:ring-4 focus-visible:ring-amber-500"
            : "cursor-default"
        }`}
      >
        <div
          className={`text-xs font-bold ${
            isUnknown
              ? "text-slate-800"
              : isFree
                ? "text-emerald-900"
                : "text-rose-900"
          }`}
        >
          {bay.id}
        </div>
        <div className="my-2 flex justify-center">
          {isUnknown ? (
            <EyeOff className="w-5 h-5 text-slate-400" />
          ) : isFree ? (
            <CheckCircle2 className="w-5 h-5 text-emerald-700" />
          ) : (
            <Car className="w-5 h-5 text-rose-700" />
          )}
        </div>
        <div
          className={`text-[11px] font-semibold leading-tight ${
            isUnknown
              ? "text-slate-400"
              : isFree
                ? "text-emerald-800"
                : "text-rose-800"
          }`}
        >
          {isUnknown ? "Unknown" : isFree ? "Available" : "Occupied"}
        </div>
        <div
          className={`mt-1.5 text-[10px] uppercase tracking-wide px-1.5 py-0.5 rounded text-center leading-tight ${
            isStaff
              ? "bg-yellow-200 text-yellow-950"
              : "bg-slate-100 text-slate-600"
          }`}
        >
          {bay.type === "oku" ? "reserved" : bay.type}
        </div>
      </button>
    );
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start">
        <div className="min-w-0 flex-1">
          <h2 className="text-2xl font-bold text-slate-900">{lot.name}</h2>
          <p className="text-xs text-slate-500">{lot.zone} · USM Main Campus</p>
        </div>
        {lot.backendId !== undefined && (
          <div className="flex max-w-full flex-wrap items-center justify-end gap-3 self-end sm:ml-auto sm:self-start">
            {submittedComplaint !== null && (
              <div
                aria-live="polite"
                className="flex items-center gap-2 rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800"
                role="status"
              >
                <CheckCircle2 aria-hidden="true" className="h-4 w-4 shrink-0" />
                <span>
                  Violation submitted successfully. Complaint #
                  {submittedComplaint} is under review.
                </span>
              </div>
            )}
            <button
              className="inline-flex shrink-0 items-center gap-2 rounded-lg border border-amber-500 bg-amber-400 px-3.5 py-2 text-xs font-semibold text-amber-950 shadow-sm transition-colors hover:bg-amber-500 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-amber-500 hover:cursor-pointer focus-visible:ring-offset-2"
              onClick={() => {
                setSubmittedComplaint(null);
                setReporting(true);
              }}
              type="button"
            >
              <Flag className="h-3.5 w-3.5" />
              Report a violation
            </button>
          </div>
        )}
        {reporting && !selectedBay && (
          <div
            aria-live="polite"
            className="mt-3 flex w-full items-center gap-3 rounded-xl border-2 border-amber-300 bg-amber-50 p-3.5 shadow-sm ring-2 ring-amber-100"
            role="status"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-amber-200 text-amber-900">
              <MousePointerClick aria-hidden="true" className="h-5 w-5" />
            </span>
            <div className="min-w-0 flex-1">
              <p className="font-bold text-amber-950">
                Select the parking bay involved
              </p>
              <p className="mt-0.5 text-xs text-amber-900">
                Click a highlighted bay in the parking layout below.
              </p>
            </div>
            <button
              className="rounded-lg bg-rose-600  hover:cursor-pointer px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-rose-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-500 focus-visible:ring-offset-2"
              onClick={() => setReporting(false)}
              type="button"
            >
              Cancel
            </button>
          </div>
        )}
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
                  <Briefcase className="w-3.5 h-3.5 text-amber-700" /> Staff
                </span>
                <span className="font-bold text-slate-900">
                  {staff.free} / {staff.total}
                </span>
              </div>
              <div className="flex justify-between items-center">
                <span className="text-slate-600 font-medium flex items-center gap-1">
                  <Bookmark className="w-3.5 h-3.5 text-blue-600" /> Reserved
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

          {/* Road runs right across the top, down the right side, then left
              between the A and L rows. Bay 01 of each row starts at the right. */}
          <div
            aria-label="Scrollable parking layout"
            className="overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-600 focus-visible:ring-offset-2"
            role="region"
            tabIndex={0}
          >
            <div className="w-max min-w-full">
              <div className="relative my-4">
                <div className="relative z-10 px-12">
                  <Aisle entrance />
                  {rows
                    .filter(([prefix]) => prefix !== "L")
                    .map(([prefix, group]) => (
                      <div
                        key={prefix}
                        className="flex flex-row-reverse flex-nowrap my-2.5 gap-2.5"
                      >
                        {group.map((bay) => renderBayCard(bay))}
                      </div>
                    ))}
                  <Aisle returnLane />
                </div>
                <div
                  className="pointer-events-none absolute inset-y-0 left-0 z-0 flex w-12 items-center justify-center rounded-l-lg border border-slate-200 bg-white"
                  role="img"
                  aria-label="Road continues up to the entrance"
                >
                  <span className="absolute inset-y-0 left-1/2 border-l-2 border-dashed border-slate-300" />
                  <ArrowUp
                    className="relative z-10 h-7 w-7 text-slate-400"
                    aria-hidden="true"
                  />
                </div>
                <div
                  className="pointer-events-none absolute inset-y-0 right-0 z-0 flex w-12 items-center justify-center rounded-r-lg border border-slate-200 bg-white"
                  role="img"
                  aria-label="Road continues down to the return lane"
                >
                  <span className="absolute inset-y-0 left-1/2 border-l-2 border-dashed border-slate-300" />
                  <ArrowDown
                    className="relative z-10 h-7 w-7 text-slate-400"
                    aria-hidden="true"
                  />
                </div>
              </div>
              {rows
                .filter(([prefix]) => prefix === "L")
                .map(([prefix, group]) => (
                  <div
                    key={prefix}
                    className="flex flex-row-reverse flex-nowrap my-2.5 gap-2.5"
                  >
                    {group.map((bay) => renderBayCard(bay))}
                  </div>
                ))}
            </div>
          </div>
        </div>
      </div>
      {selectedBay && lot.backendId !== undefined && (
        <ComplaintModal
          bayCode={selectedBay.id}
          locationId={lot.backendId}
          locationName={lot.name}
          onClose={() => setSelectedBay(null)}
          onSubmitted={(complaintId) => {
            setSelectedBay(null);
            setReporting(false);
            setSubmittedComplaint(complaintId);
          }}
        />
      )}
    </div>
  );
}
