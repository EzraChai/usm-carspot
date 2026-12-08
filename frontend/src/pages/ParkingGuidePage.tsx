export default function ParkingGuidePage() {
  return (
    <div className="max-w-2xl bg-white rounded-2xl border border-slate-200/90 p-6 space-y-4">
      <h2 className="text-lg font-bold text-slate-900">USM Campus Parking Guide</h2>
      <p className="text-xs text-slate-600 leading-relaxed">
        CarSpot monitors car parking availability across USM Main Campus in real
        time using existing CCTV feeds. Check lot availability before entering a
        zone to reduce queuing and search time.
      </p>
      <div className="grid sm:grid-cols-3 gap-3 pt-2 text-xs">
        <div className="p-3.5 rounded-xl bg-emerald-50/70 border border-emerald-200/80">
          <p className="font-bold text-[#0B6E4F]">General Bays</p>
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
        <div className="p-3.5 rounded-xl bg-blue-50/70 border border-blue-200/80">
          <p className="font-bold text-blue-800">OKU Accessible</p>
          <p className="text-slate-600 mt-1">
            Reserved exclusively for registered disabled drivers.
          </p>
        </div>
      </div>
    </div>
  );
}
