import { Link, useParams } from 'react-router-dom';
import LotSlotView from '../components/LotSlotView';
import type { ParkingLot } from '../data/mockParkingData';

interface LotPageProps {
  lots: ParkingLot[];
}

export default function LotPage({ lots }: LotPageProps) {
  const { lotId } = useParams();

  const lot = lots.find((l) => l.id === lotId);

  if (!lot) {
    return (
      <div className="max-w-2xl bg-white rounded-2xl border border-slate-200/90 p-6 text-center space-y-3">
        <h2 className="text-lg font-bold text-slate-900">Parking area not found</h2>
        <p className="text-xs text-slate-600">
          The parking area you are looking for does not exist or is no longer
          monitored.
        </p>
        <Link
          to="/"
          className="inline-block text-xs font-semibold text-[#0B6E4F] hover:underline"
        >
          Back to campus map
        </Link>
      </div>
    );
  }

  return <LotSlotView lot={lot} />;
}
