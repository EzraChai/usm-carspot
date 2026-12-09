import { useState, useEffect, useRef } from 'react';
import { MapContainer, TileLayer, Marker, useMap } from 'react-leaflet';
import L from 'leaflet';
import {
  Search,
  ChevronRight,
  ArrowRight,
  Map as MapIcon,
  Plus,
  Minus,
  LocateFixed,
  Accessibility,
} from 'lucide-react';
import { USM_CENTER, USM_BOUNDS } from '../data/parkingData';
import type { ParkingLot } from '../data/parkingData';

interface CampusMapViewProps {
  lots: ParkingLot[];
  onSelectLot: (lotId: string) => void;
}

function getLotStats(lot: ParkingLot) {
  const total = lot.bays.length;
  const occupied = lot.bays.filter((bay) => bay.status === 'occupied').length;
  const available = lot.bays.filter((bay) => bay.status === 'empty').length;
  const unknown = total - occupied - available;
  return { total, occupied, available, unknown };
}

function createLotMarkerIcon(lot: ParkingLot, isSelected: boolean): L.DivIcon {
  const { total, available, unknown } = getLotStats(lot);
  const pillText =
    unknown > 0
      ? `${available} free · checking`
      : available === 0
        ? 'Full'
        : `${available} free`;

  const pillClasses = isSelected
    ? 'bg-[#0284C7] text-white border-[#0369A1] shadow-md'
    : 'bg-white text-slate-800 border-slate-300 shadow-md hover:border-slate-400';

  const pointerColor = isSelected ? 'border-t-[#0284C7]' : 'border-t-white';

  const calloutHtml = isSelected
    ? `
      <div class="mb-2 bg-white rounded-xl shadow-lg border border-slate-200 px-3.5 py-2.5 text-left min-w-[215px] pointer-events-auto">
        <div class="font-bold text-slate-900 text-xs leading-snug">
          ${escapeHtml(lot.code)} · ${escapeHtml(lot.name)}
        </div>
        <div class="text-[11px] text-slate-500 mt-0.5 flex items-center gap-1.5">
          <span>${available} of ${total} bays available${unknown > 0 ? ` · ${unknown} checking` : ''}</span>
          <span>·</span>
          <span class="text-[#0369A1] font-semibold hover:underline">View slots →</span>
        </div>
      </div>
    `
    : '';

  return L.divIcon({
    className: 'carspot-marker-wrapper',
    html: `
      <div class="flex flex-col items-center -translate-x-1/2 -translate-y-full select-none">
        ${calloutHtml}
        <div class="relative flex items-center gap-1.5 px-3 py-1 rounded-full border text-xs font-semibold whitespace-nowrap transition-all ${pillClasses}">
          <span class="${isSelected ? 'font-bold' : 'font-bold text-slate-900'}">${escapeHtml(lot.id)}</span>
          <span class="${isSelected ? 'opacity-50' : 'text-slate-300'}">|</span>
          <span class="${isSelected ? 'font-medium' : 'font-medium text-slate-700'}">${pillText}</span>
          <div class="w-0 h-0 border-l-[5px] border-l-transparent border-r-[5px] border-r-transparent border-t-[6px] ${pointerColor} absolute -bottom-[6px] left-1/2 -translate-x-1/2"></div>
        </div>
      </div>
    `,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
  });
}

function escapeHtml(value: string) {
  return value.replace(/[&<>"']/g, (character) => {
    const entities: Record<string, string> = {
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;',
    };
    return entities[character];
  });
}

function hasCoordinates(
  lot: ParkingLot
): lot is ParkingLot & { coords: [number, number] } {
  return lot.coords !== undefined;
}

function FlyToSelectedLot({ lot }: { lot?: ParkingLot }) {
  const map = useMap();

  useEffect(() => {
    if (lot?.coords) {
      map.flyTo(lot.coords, 17, { duration: 0.6 });
    }
  }, [lot, map]);

  return null;
}

function MapControls({
  center,
  onResetSelection,
}: {
  center: [number, number];
  onResetSelection: () => void;
}) {
  const map = useMap();

  return (
    <div className="absolute top-3.5 right-3.5 z-[500] flex flex-col gap-2">
      <div className="bg-white rounded-xl shadow-md border border-slate-200 overflow-hidden flex flex-col">
        <button
          type="button"
          onClick={() => map.zoomIn()}
          className="p-2 text-slate-700 hover:bg-slate-50 border-b border-slate-100 transition"
          title="Zoom in"
        >
          <Plus className="w-4 h-4" />
        </button>
        <button
          type="button"
          onClick={() => map.zoomOut()}
          className="p-2 text-slate-700 hover:bg-slate-50 transition"
          title="Zoom out"
        >
          <Minus className="w-4 h-4" />
        </button>
      </div>

      <button
        type="button"
        onClick={() => {
          onResetSelection();
          map.flyTo(center, 16, { duration: 0.6 });
        }}
        className="p-2 bg-white rounded-xl shadow-md border border-slate-200 text-slate-700 hover:bg-slate-50 transition"
        title="Show full USM campus"
      >
        <LocateFixed className="w-4 h-4" />
      </button>
    </div>
  );
}

export default function CampusMapView({ lots, onSelectLot }: CampusMapViewProps) {
  const [searchQuery, setSearchQuery] = useState('');
  const [activeLotId, setActiveLotId] = useState<string>(lots[0]?.id || 'PA');
  const [shouldFly, setShouldFly] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, []);

  const filteredLots = lots.filter(
    (lot) =>
      lot.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      lot.zone.toLowerCase().includes(searchQuery.toLowerCase()) ||
      lot.code.toLowerCase() === searchQuery.toLowerCase()
  );

  const activeLot = lots.find((l) => l.id === activeLotId);

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-stretch">
      <div className="lg:col-span-4 xl:col-span-3 flex flex-col gap-3">
        <div className="relative">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            ref={searchInputRef}
            type="text"
            placeholder="Search parking areas"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-9 pr-14 py-2.5 bg-white border border-slate-200/90 rounded-xl text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none focus:border-[#0284C7] focus:ring-1 focus:ring-[#0284C7] transition"
          />
          <kbd className="absolute right-3 top-1/2 -translate-y-1/2 text-[10px] font-medium text-slate-400 bg-slate-100 px-1.5 py-0.5 rounded border border-slate-200/80">
            ⌘ K
          </kbd>
        </div>

        <div className="flex items-center justify-between text-xs px-0.5 pt-1">
          <span className="font-semibold text-slate-700">Parking areas</span>
          <span className="text-slate-400">{lots.length} areas</span>
        </div>

        <div className="space-y-2.5 max-h-[430px] overflow-y-auto pr-0.5">
          {filteredLots.map((lot) => {
            const { total, occupied, available, unknown } = getLotStats(lot);
            const isSelected = activeLotId === lot.id;
            const fillPercent = total > 0 ? (available / total) * 100 : 0;

            return (
              <div
                key={lot.id}
                onClick={() => {
                  setActiveLotId(lot.id);
                  setShouldFly(true);
                }}
                className={`p-3.5 rounded-2xl bg-white transition-all cursor-pointer ${
                  isSelected
                    ? 'border-[1.5px] border-[#0284C7] shadow-xs'
                    : 'border border-slate-200/90 hover:border-slate-300'
                }`}
              >
                <div className="flex items-center justify-between gap-2.5">
                  <div className="flex items-center gap-3 min-w-0">
                    <div
                      className={`w-8 h-8 rounded-lg font-bold text-xs flex items-center justify-center shrink-0 transition-colors ${
                        isSelected
                          ? 'bg-[#0284C7] text-white'
                          : 'bg-slate-100 text-slate-700'
                      }`}
                    >
                      {lot.code}
                    </div>
                    <div className="min-w-0">
                      <h3 className="font-semibold text-slate-900 text-xs truncate">
                        {lot.name}
                      </h3>
                      <p className="text-[11px] text-slate-400 mt-0.5 truncate">
                        {lot.zone} · {total} bays
                      </p>
                    </div>
                  </div>
                  <ChevronRight className="w-4 h-4 text-slate-400 shrink-0" />
                </div>

                <div className="mt-3 flex items-center justify-between text-[11px]">
                  {available === 0 && unknown === 0 ? (
                    <span className="font-medium text-slate-500">
                      Full · 0 available
                    </span>
                  ) : (
                    <span className="font-semibold text-[#0369A1]">
                      {available > 0 ? `${available} available` : ''}
                      {available > 0 && unknown > 0 ? ' · ' : ''}
                      {unknown > 0 ? `${unknown} checking` : ''}
                    </span>
                  )}

                  {isSelected ? (
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        onSelectLot(lot.id);
                      }}
                      className="font-semibold text-[#0369A1] hover:underline inline-flex items-center gap-1"
                    >
                      View parking slots <ArrowRight className="w-3 h-3" />
                    </button>
                  ) : (
                    <span className="text-slate-400">{occupied} occupied</span>
                  )}
                </div>

                <div className="w-full h-1 bg-slate-100 rounded-full overflow-hidden mt-2">
                  <div
                    className="h-full bg-[#0284C7] rounded-full transition-all duration-300"
                    style={{ width: `${fillPercent}%` }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        <div className="p-3.5 rounded-2xl bg-white border border-slate-200/80 flex items-start gap-2.5 text-[11px] text-slate-500 leading-relaxed">
          <Accessibility className="w-4 h-4 text-slate-400 shrink-0 mt-0.5" />
          <div>
            <p>
              General, reserved and OKU bays are shown in each area&apos;s slot view.
            </p>
            {lots.some((lot) => !lot.coords) && (
              <p className="mt-1 text-amber-700">
                Some areas are missing map coordinates.
              </p>
            )}
          </div>
        </div>
      </div>

      <div className="lg:col-span-8 xl:col-span-9 h-[560px] lg:h-[600px] rounded-2xl overflow-hidden border border-slate-200/90 relative shadow-xs">
        <div className="absolute top-3.5 left-3.5 z-[500] bg-white/95 backdrop-blur-xs px-3 py-1.5 rounded-xl border border-slate-200 shadow-sm flex items-center gap-2 text-xs font-medium text-slate-700">
          <MapIcon className="w-3.5 h-3.5 text-[#0369A1]" />
          <span>USM campus map</span>
        </div>

        <MapContainer
          center={USM_CENTER}
          zoom={16}
          minZoom={15}
          maxZoom={19}
          maxBounds={USM_BOUNDS}
          maxBoundsViscosity={0.8}
          zoomControl={false}
          attributionControl={false}
        >
          <TileLayer url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png" />

          {shouldFly && <FlyToSelectedLot lot={activeLot} />}

          <MapControls
            center={USM_CENTER}
            onResetSelection={() => setShouldFly(false)}
          />

          {lots.filter(hasCoordinates).map((lot) => {
            const isSelected = activeLotId === lot.id;
            return (
              <Marker
                key={lot.id}
                position={lot.coords}
                icon={createLotMarkerIcon(lot, isSelected)}
                zIndexOffset={isSelected ? 1000 : 100}
                eventHandlers={{
                  click: () => {
                    if (isSelected) {
                      onSelectLot(lot.id);
                    } else {
                      setActiveLotId(lot.id);
                      setShouldFly(false);
                    }
                  },
                }}
              />
            );
          })}
        </MapContainer>

        <div className="absolute bottom-3.5 left-3.5 z-[500] bg-white/95 backdrop-blur-xs px-2.5 py-1 rounded-lg border border-slate-200 shadow-xs text-[10px] text-slate-600">
          ©{' '}
          <a
            href="https://www.openstreetmap.org/copyright"
            target="_blank"
            rel="noreferrer"
            className="underline hover:text-slate-900"
          >
            OpenStreetMap
          </a>{' '}
          contributors · USM Main Campus
        </div>

        <div className="absolute bottom-3.5 right-3.5 z-[500] bg-white/90 px-2 py-1 rounded-lg border border-slate-200 flex flex-col items-center text-[10px] font-bold text-slate-700 select-none">
          <span>N</span>
          <span className="text-xs leading-none">▲</span>
        </div>
      </div>
    </div>
  );
}