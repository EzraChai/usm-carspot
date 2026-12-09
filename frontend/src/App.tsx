import { useState } from 'react';
import {
  GraduationCap,
  ChevronDown,
  HelpCircle,
  Info,
  Radio,
  AlertTriangle,
} from 'lucide-react';
import { useParkingFeed } from './hooks/useParkingFeed';
import CampusMapView from './components/CampusMapView';
import LotSlotView from './components/LotSlotView';

export default function App() {
  const { lots, secondsAgo, isStale, connectionMode, error } = useParkingFeed();
  const [selectedLotId, setSelectedLotId] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'find' | 'guide'>('find');

  const totalBays = lots.reduce((sum, l) => sum + l.bays.length, 0);
  const availableBays = lots.reduce(
    (sum, lot) =>
      sum + lot.bays.filter((bay) => bay.status === 'empty').length,
    0
  );
  const unknownBays = lots.reduce(
    (sum, lot) =>
      sum + lot.bays.filter((bay) => bay.status === 'unknown').length,
    0
  );

  const selectedLot = lots.find((l) => l.id === selectedLotId);

  return (
    <div className="min-h-screen flex flex-col bg-[#F0F9FF] text-slate-900">
      <header className="bg-white border-b border-slate-200/80 px-4 sm:px-8">
        <div className="max-w-[1380px] mx-auto h-14 flex items-center justify-between gap-4">
          <div className="flex items-center gap-4">
            <button
              type="button"
              onClick={() => {
                setSelectedLotId(null);
                setActiveTab('find');
              }}
              className="flex items-center gap-2.5 text-left"
            >
              <div className="w-7 h-7 rounded-lg bg-[#0284C7] text-white font-bold text-sm flex items-center justify-center">
                P
              </div>
              <span className="font-bold text-base tracking-tight text-slate-900">
                CarSpot
              </span>
            </button>

            <div className="hidden sm:flex items-center gap-1.5 text-xs font-medium text-slate-600 pl-3 border-l border-slate-200">
              <GraduationCap className="w-4 h-4 text-slate-400" />
              <span>USM - Main campus</span>
              <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
            </div>
          </div>

          <nav className="flex items-center gap-6 h-full text-xs font-medium">
            <button
              type="button"
              onClick={() => {
                setActiveTab('find');
                setSelectedLotId(null);
              }}
              className={`h-full flex items-center border-b-2 transition ${
                activeTab === 'find'
                  ? 'border-[#0369A1] text-[#0369A1] font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              Find parking
            </button>
            <button
              type="button"
              onClick={() => setActiveTab('guide')}
              className={`h-full flex items-center border-b-2 transition ${
                activeTab === 'guide'
                  ? 'border-[#0369A1] text-[#0369A1] font-semibold'
                  : 'border-transparent text-slate-500 hover:text-slate-800'
              }`}
            >
              Parking guide
            </button>
          </nav>

          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setActiveTab('guide')}
              className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800 transition"
            >
              <HelpCircle className="w-3.5 h-3.5" />
              <span>Help</span>
            </button>
            <div className="w-7 h-7 rounded-full bg-[#E0F2FE] text-[#0369A1] font-semibold text-[11px] flex items-center justify-center">
              NA
            </div>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-[1380px] w-full mx-auto px-4 sm:px-8 py-6">
        {error && (
          <div
            role="alert"
            className="mb-4 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800"
          >
            {error}
          </div>
        )}
        {activeTab === 'guide' ? (
          <div className="max-w-2xl bg-white rounded-2xl border border-slate-200/90 p-6 space-y-4">
            <h2 className="text-lg font-bold text-slate-900">USM Campus Parking Guide</h2>
            <p className="text-xs text-slate-600 leading-relaxed">
              CarSpot monitors car parking availability across USM Main Campus in real
              time using existing CCTV feeds. Check lot availability before entering a
              zone to reduce queuing and search time.
            </p>
            <div className="grid sm:grid-cols-3 gap-3 pt-2 text-xs">
              <div className="p-3.5 rounded-xl bg-sky-50/70 border border-sky-200/80">
                <p className="font-bold text-[#0369A1]">General Bays</p>
                <p className="text-slate-600 mt-1">
                  Open to vehicles displaying a valid USM student or visitor sticker.
                </p>
              </div>
              <div className="p-3.5 rounded-xl bg-amber-50/70 border border-amber-200/80">
                <p className="font-bold text-amber-800">Reserved Bays</p>
                <p className="text-slate-600 mt-1">
                  Strictly for designated staff or official permit holders.
                </p>
              </div>
              <div className="p-3.5 rounded-xl bg-sky-50/70 border border-sky-200/80">
                <p className="font-bold text-blue-800">OKU Accessible</p>
                <p className="text-slate-600 mt-1">
                  Reserved exclusively for registered disabled drivers.
                </p>
              </div>
            </div>
          </div>
        ) : selectedLot ? (
          <LotSlotView lot={selectedLot} onBack={() => setSelectedLotId(null)} />
        ) : (
          <>
            <div className="flex flex-wrap items-end justify-between gap-4 mb-5">
              <div>
                <p className="text-[10px] font-bold uppercase tracking-widest text-[#0369A1]">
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
                  <div className="text-2xl font-bold text-[#0369A1] leading-none">
                    {availableBays}{' '}
                    <span className="text-sm font-normal text-slate-400">
                      / {totalBays}
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-400 mt-1">
                    {unknownBays > 0
                      ? `${unknownBays} statuses checking · `
                      : ''}
                    across {lots.length} areas
                  </p>
                </div>

                {connectionMode === 'live' ? (
                  <div
                    className={`px-2.5 py-1 rounded-md border text-[11px] font-medium flex items-center gap-1.5 ${
                      isStale
                        ? 'bg-amber-50 border-amber-200 text-amber-800'
                        : 'bg-sky-50 border-sky-200 text-[#0369A1]'
                    }`}
                  >
                    {isStale ? (
                      <AlertTriangle className="w-3 h-3" />
                    ) : (
                      <Radio className="w-3 h-3 animate-pulse" />
                    )}
                    <span>
                      {isStale ? `Stale · ${secondsAgo}s ago` : `Live · ${secondsAgo}s ago`}
                    </span>
                  </div>
                ) : connectionMode === 'connecting' ? (
                  <span className="px-2.5 py-1 rounded-md bg-sky-50 border border-sky-200 text-[#0369A1] text-[11px] font-medium">
                    Connecting
                  </span>
                ) : (
                  <span className="px-2.5 py-1 rounded-md bg-rose-50 border border-rose-200 text-rose-800 text-[11px] font-medium">
                    Live feed unavailable
                  </span>
                )}
              </div>
            </div>

            {lots.length > 0 ? (
              <CampusMapView lots={lots} onSelectLot={setSelectedLotId} />
            ) : (
              <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center text-sm text-slate-500">
                {connectionMode === 'connecting'
                  ? 'Connecting to the live parking feed…'
                  : 'No live parking data is available.'}
              </div>
            )}
          </>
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
              {connectionMode === 'live'
                ? `Live CCTV occupancy feed · Last updated ${secondsAgo}s ago`
                : connectionMode === 'connecting'
                  ? 'Connecting to live CCTV occupancy feed'
                  : 'Live occupancy feed unavailable'}
            </span>
          </span>
        </div>
      </footer>
    </div>
  );
}