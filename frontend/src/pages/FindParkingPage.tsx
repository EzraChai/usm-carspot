import { useNavigate } from "react-router-dom";
import { AlertTriangle, Radio } from "lucide-react";
import CampusMapView from "../components/CampusMapView";
import type { ParkingLot } from "../data/mockParkingData";

interface FindParkingPageProps {
  lots: ParkingLot[];
  secondsAgo: number;
  isStale: boolean;
  connectionMode: "live" | "sample" | "disconnected";
}

export default function FindParkingPage({
  lots,
  secondsAgo,
  isStale,
  connectionMode,
}: FindParkingPageProps) {
  const navigate = useNavigate();

  // Only genuinely empty bays count as available; "unknown" (obstructed
  // camera view) bays are reported separately and never shown as free.
  const totalBays = lots.reduce((sum, l) => sum + l.bays.length, 0);
  const availableBays = lots.reduce(
    (sum, l) =>
      sum +
      l.bays.filter((b) => !b.isOccupied && b.status !== "unknown").length,
    0,
  );

  return (
    <>
      <div className="flex flex-wrap items-end justify-between gap-4 mb-5">
        <div>
          <p className="text-[10px] font-bold uppercase tracking-widest text-[#0B6E4F]">
            PARK SMART. ARRIVE EASY.
          </p>
          <h1 className="text-2xl font-bold text-slate-900 tracking-tight mt-0.5">
            Find your space on campus.
          </h1>
          <p className="text-xs text-slate-500 mt-1">
            Choose a parking area on the map to explore individual bays.
          </p>
        </div>

        <div className="flex items-center gap-4">
          <div className="text-right">
            <div className="text-2xl font-bold text-[#0B6E4F] leading-none">
              {availableBays}{" "}
              <span className="text-sm font-normal text-slate-400">
                / {totalBays}
              </span>
            </div>
            <p className="text-[11px] text-slate-400 mt-1">
              bays available across {lots.length} areas
            </p>
          </div>

          {connectionMode === "live" ? (
            <div
              className={`px-2.5 py-1 rounded-md border text-[11px] font-medium flex items-center gap-1.5 ${
                isStale
                  ? "bg-amber-50 border-amber-200 text-amber-800"
                  : "bg-emerald-50 border-emerald-200 text-[#0B6E4F]"
              }`}
            >
              {isStale ? (
                <AlertTriangle className="w-3 h-3" />
              ) : (
                <Radio className="w-3 h-3 animate-pulse" />
              )}
              <span>
                {isStale
                  ? `Stale · ${secondsAgo}s ago`
                  : `Live · ${secondsAgo}s ago`}
              </span>
            </div>
          ) : (
            <span className="px-2.5 py-1 rounded-md bg-[#FDF8EE] border border-[#F0DFC0] text-[#9A6B21] text-[11px] font-medium">
              Sample data
            </span>
          )}
        </div>
      </div>

      <CampusMapView
        lots={lots}
        onSelectLot={(lotId) => navigate(`/lots/${lotId}`)}
      />
    </>
  );
}
