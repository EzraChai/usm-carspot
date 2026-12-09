import { useEffect, useState } from "react";
import {
  Accessibility,
  ArrowLeft,
  Briefcase,
  Car,
  CheckCircle2,
  EyeOff,
  RefreshCw,
} from "lucide-react";
import { getLivePlaceBays } from "../services/api";
import "./LiveLotView.css";

// Row order of the physical lot, top to bottom: B, then A, then L.
const ROW_ORDER = ["B", "A", "L"];

function rowPrefix(bayId) {
  return bayId.match(/^[A-Za-z]+/)?.[0] ?? "#";
}

function rowSortKey(prefix) {
  const index = ROW_ORDER.indexOf(prefix);

  return index === -1 ? ROW_ORDER.length : index;
}

function bayNumber(bayId) {
  return Number(bayId.match(/\d+$/)?.[0] ?? 0);
}

function groupBaysByRow(bays) {
  const groups = new Map();

  for (const bay of bays) {
    const prefix = rowPrefix(bay.bay_id);
    const group = groups.get(prefix) ?? [];

    group.push(bay);
    groups.set(prefix, group);
  }

  return [...groups.entries()]
    .sort((a, b) => rowSortKey(a[0]) - rowSortKey(b[0]))
    .map(([prefix, group]) => [
      prefix,
      [...group].sort((x, y) => bayNumber(x.bay_id) - bayNumber(y.bay_id)),
    ]);
}

function formatTime(value) {
  if (!value) return "-";

  return new Date(value).toLocaleTimeString();
}

const TYPE_ORDER = ["General", "Staff", "OKU", "Unassigned"];

function typeClass(bayType) {
  switch (bayType) {
    case "Staff":
      return "staff";
    case "OKU":
      return "oku";
    default:
      return "general";
  }
}

function TypeIcon({ type }) {
  if (type === "Staff") return <Briefcase className="type-icon staff" />;
  if (type === "OKU") return <Accessibility className="type-icon oku" />;

  return <Car className="type-icon general" />;
}

function Aisle() {
  return (
    <div className="lot-aisle">
      <span>ONE-WAY DRIVE AISLE</span>
    </div>
  );
}

function LiveLotView({ locationId, name, zoneName, onBack }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;

    async function loadPlace() {
      try {
        const result = await getLivePlaceBays(locationId);

        if (!cancelled) {
          setData(result);
          setError("");
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message || "Failed to load live occupancy.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    loadPlace();

    const interval = setInterval(loadPlace, 10000);

    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, [locationId]);
  function renderBay(bay) {
    const isUnknown = bay.status === "unknown";
    const isFree = bay.status === "empty";

    return (
      <div
        key={bay.bay_id}
        title={
          isUnknown
            ? "Camera view obstructed - status unknown"
            : undefined
        }
        className={`lot-bay ${isUnknown ? "unknown" : isFree ? "free" : "occupied"}`}
      >
        <div className="lot-bay-id">{bay.bay_id}</div>

        <div className="lot-bay-icon">
          {isUnknown ? (
            <EyeOff className="icon-unknown" />
          ) : isFree ? (
            <CheckCircle2 className="icon-free" />
          ) : (
            <Car className="icon-occupied" />
          )}
        </div>

        <div
          className={`lot-bay-status ${
            isUnknown ? "unknown" : isFree ? "free" : "occupied"
          }`}
        >
          {isUnknown ? "Unknown" : isFree ? "Available" : "Occupied"}
        </div>

        <div className={`lot-bay-type ${typeClass(bay.bay_type)}`}>
          {bay.bay_type || "Unassigned"}
        </div>
      </div>
    );
  }

  const rows = data ? groupBaysByRow(data.bays) : [];

  const typeBreakdown = data
    ? TYPE_ORDER.map((type) => {
        const subset = data.bays.filter(
          (bay) => (bay.bay_type || "Unassigned") === type
        );

        return {
          type,
          free: subset.filter((bay) => bay.status === "empty").length,
          total: subset.length,
        };
      }).filter((entry) => entry.total > 0)
    : [];
  return (
    <div className="lot-view">
      <div className="lot-view-header">
        <button className="lot-back-btn" onClick={onBack}>
          <ArrowLeft className="icon-back" />
          Back to Parking Management
        </button>

        <div>
          <h2>{name}</h2>
          <p>
            {zoneName} · USM Main Campus · live detection
            {data?.last_updated
              ? ` · updated ${formatTime(data.last_updated)}`
              : ""}
          </p>
        </div>
      </div>

      {error && <div className="parking-error">{error}</div>}

      {loading && !data ? (
        <div className="lot-loading">Loading live parking availability...</div>
      ) : (
        data && (
          <div className="lot-view-grid">
            <div className="lot-summary">
              <span className="lot-summary-label">Area Availability</span>

              <div className="lot-summary-count">
                <strong>{data.empty_bays}</strong>
                <span>/ {data.total_bays}</span>
              </div>

              <p>
                {data.empty_bays} bays available · {data.occupied_bays} occupied
                {data.unknown_bays > 0
                  ? ` · ${data.unknown_bays} unknown (view obstructed)`
                  : ""}
              </p>

              <div className="lot-summary-progress">
                <div
                  className="lot-summary-progress-fill"
                  style={{ width: `${data.occupancy_percentage}%` }}
                />
              </div>

              <p className="lot-occupancy">
                {data.occupancy_percentage}% occupied
              </p>

              <div className="lot-type-breakdown">
                {typeBreakdown.map((entry) => (
                  <div className="lot-type-row" key={entry.type}>
                    <span className="lot-type-name">
                      <TypeIcon type={entry.type} />
                      {entry.type}
                    </span>
                    <strong>
                      {entry.free} / {entry.total}
                    </strong>
                  </div>
                ))}
              </div>

              <div className="lot-summary-live">
                <RefreshCw className="icon-live" />
                Refreshes automatically every 10 seconds
              </div>
            </div>

            <div className="lot-layout">
              <div className="lot-layout-heading">
                <h3>Parking layout</h3>
                <span className="lot-layout-note">
                  Bay 01 of each row starts at the right
                </span>
              </div>

              <Aisle />

              {rows.map(([prefix, group], index) => {
                const previous = index > 0 ? rows[index - 1][0] : undefined;
                const aisleBetween = previous === "A" && prefix === "L";

                return (
                  <div key={prefix}>
                    {aisleBetween && <Aisle />}
                    <div className="lot-row">
                      {group.map((bay) => renderBay(bay))}
                    </div>
                  </div>
                );
              })}

              {rows.length === 0 && (
                <p className="lot-no-bays">
                  No bays are reporting occupancy for this place yet.
                </p>
              )}
            </div>
          </div>
        )
      )}
    </div>
  );
}

export default LiveLotView;
