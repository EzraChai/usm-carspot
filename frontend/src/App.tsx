import { Link, NavLink, Route, Routes } from "react-router-dom";
import { GraduationCap, HelpCircle, Info, Loader2 } from "lucide-react";
import { useParkingFeed } from "./hooks/useParkingFeed";
import FindParkingPage from "./pages/FindParkingPage";
import ParkingGuidePage from "./pages/ParkingGuidePage";
import LotPage from "./pages/LotPage";

export default function App() {
  const { lots, secondsAgo, isStale, connectionMode, loading } = useParkingFeed();

  return (
    <div className="min-h-screen flex flex-col bg-[#F7F8F6] text-slate-900">
      <header className="bg-white border-b border-slate-200/80 px-4 sm:px-8">
        <div className="max-w-[1380px] mx-auto h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <Link to="/" className="flex items-center gap-2.5 text-left">
              <div className="w-7 h-7 rounded-lg bg-[#0B6E4F] text-white font-bold text-sm flex items-center justify-center">
                P
              </div>
              <span className="font-bold text-base tracking-tight text-slate-900">
                CarSpot
              </span>
            </Link>

            <div className="hidden sm:flex items-center gap-1.5 text-xs font-medium text-slate-600 pl-3 border-l border-slate-200">
              <GraduationCap className="w-4 h-4 text-slate-400" />
              <span>USM - Main campus</span>
            </div>
          </div>

          <nav className="flex items-center gap-6 h-full text-xs font-medium">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                `h-full flex items-center border-b-2 transition ${
                  isActive
                    ? "border-[#0B6E4F] text-[#0B6E4F] font-semibold"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`
              }
            >
              Find parking
            </NavLink>
            <NavLink
              to="/parking-guide"
              className={({ isActive }) =>
                `h-full flex items-center border-b-2 transition ${
                  isActive
                    ? "border-[#0B6E4F] text-[#0B6E4F] font-semibold"
                    : "border-transparent text-slate-500 hover:text-slate-800"
                }`
              }
            >
              Parking guide
            </NavLink>
          </nav>

          <div className="flex items-center gap-3">
            <Link
              to="/parking-guide"
              className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 transition"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span>Help</span>
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-[1380px] w-full mx-auto px-4 sm:px-8 py-6">
        {loading ? (
          <div className="flex flex-col items-center justify-center gap-4 py-24 text-center">
            <Loader2 className="w-8 h-8 text-[#0B6E4F] animate-spin" />
            <div>
              <p className="text-sm font-semibold text-slate-900">
                Connecting to the live parking feed…
              </p>
              <p className="text-xs text-slate-500 mt-1">
                Loading parking areas and current bay occupancy
              </p>
            </div>
          </div>
        ) : (
          <Routes>
            <Route
              path="/"
              element={
                <FindParkingPage
                  lots={lots}
                  secondsAgo={secondsAgo}
                  isStale={isStale}
                  connectionMode={connectionMode}
                />
              }
            />
            <Route path="/parking-guide" element={<ParkingGuidePage />} />
            <Route path="/lots/:lotId" element={<LotPage lots={lots} />} />
            <Route
              path="*"
              element={
                <div className="max-w-2xl mx-auto bg-white rounded-2xl border border-slate-200/90 p-6 text-center space-y-3">
                  <h2 className="text-lg font-bold text-slate-900">
                    Page not found
                  </h2>
                  <p className="text-xs text-slate-600">
                    The page you are looking for does not exist.
                  </p>
                  <Link
                    to="/"
                    className="inline-block text-xs font-semibold text-[#0B6E4F] hover:underline"
                  >
                    Back to campus map
                  </Link>
                </div>
              }
            />
          </Routes>
        )}
      </main>

      <footer className="border-t border-slate-200/70 px-4 sm:px-8 py-3 text-[10px] text-slate-400">
        <div className="max-w-[1380px] mx-auto flex flex-wrap items-center justify-between gap-2">
          <span className="uppercase tracking-wider font-medium">
            CARSPOT / UNIVERSITI SAINS MALAYSIA
          </span>
          <span className="flex items-center gap-1">
            <Info className="w-3 h-3" />
            <span>
              {connectionMode === "live"
                ? `Live CCTV occupancy feed · Last updated ${secondsAgo}s ago`
                : "Illustrative locations & bay counts · Sample data, not a live feed"}
            </span>
          </span>
        </div>
      </footer>
    </div>
  );
}
