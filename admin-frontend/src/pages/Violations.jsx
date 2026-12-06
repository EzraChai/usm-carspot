
import { useMemo, useState } from "react";
import "./Violations.css";

const initialViolations = [
  {
    id: "V001",
    bay: "A001",
    zone: "Engineering Zone A",
    vehicle: "ABC 1234",
    type: "Long Occupancy",
    detectedAt: "2026-12-05 09:30",
    duration: "4 hours 20 minutes",
    status: "Pending",
  },
  {
    id: "V002",
    bay: "B001",
    zone: "Engineering Zone B",
    vehicle: "PQR 5678",
    type: "Reserved Bay Misuse",
    detectedAt: "2026-12-05 10:15",
    duration: "1 hour 10 minutes",
    status: "Pending",
  },
  {
    id: "V003",
    bay: "C002",
    zone: "Main Zone A",
    vehicle: "WXY 9012",
    type: "Long Occupancy",
    detectedAt: "2026-12-04 14:20",
    duration: "5 hours 30 minutes",
    status: "Confirmed",
  },
  {
    id: "V004",
    bay: "D001",
    zone: "Residential Zone",
    vehicle: "JKL 3456",
    type: "Reserved Bay Misuse",
    detectedAt: "2026-12-04 11:45",
    duration: "45 minutes",
    status: "Dismissed",
  },
  {
    id: "V005",
    bay: "A004",
    zone: "Engineering Zone A",
    vehicle: "MNO 7890",
    type: "Long Occupancy",
    detectedAt: "2026-12-03 08:00",
    duration: "6 hours 15 minutes",
    status: "Pending",
  },
];

function Violations() {
  const [violations, setViolations] = useState(initialViolations);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [typeFilter, setTypeFilter] = useState("All");
  const [selectedViolation, setSelectedViolation] = useState(null);

  const filteredViolations = useMemo(() => {
    return violations.filter((violation) => {
      const keyword = search.toLowerCase();

      const matchesSearch =
        violation.id.toLowerCase().includes(keyword) ||
        violation.bay.toLowerCase().includes(keyword) ||
        violation.vehicle.toLowerCase().includes(keyword) ||
        violation.zone.toLowerCase().includes(keyword);

      const matchesStatus =
        statusFilter === "All" ||
        violation.status === statusFilter;

      const matchesType =
        typeFilter === "All" ||
        violation.type === typeFilter;

      return matchesSearch && matchesStatus && matchesType;
    });
  }, [violations, search, statusFilter, typeFilter]);

  const pendingCount = violations.filter(
    (v) => v.status === "Pending"
  ).length;

  const confirmedCount = violations.filter(
    (v) => v.status === "Confirmed"
  ).length;

  const dismissedCount = violations.filter(
    (v) => v.status === "Dismissed"
  ).length;

  function updateViolationStatus(id, newStatus) {
    setViolations((previous) =>
      previous.map((violation) =>
        violation.id === id
          ? { ...violation, status: newStatus }
          : violation
      )
    );

    setSelectedViolation(null);
  }

  return (
    <div className="violations-page">
      <div className="violations-header">
        <div>
          <h1>Violations Management</h1>
          <p>Review and manage detected parking violations.</p>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="violations-summary">
        <div className="violation-summary-card">
          <span>Total Violations</span>
          <h2>{violations.length}</h2>
        </div>

        <div className="violation-summary-card pending-card">
          <span>Pending Review</span>
          <h2>{pendingCount}</h2>
        </div>

        <div className="violation-summary-card confirmed-card">
          <span>Confirmed</span>
          <h2>{confirmedCount}</h2>
        </div>

        <div className="violation-summary-card dismissed-card">
          <span>Dismissed</span>
          <h2>{dismissedCount}</h2>
        </div>
      </div>

      {/* Filters */}
      <div className="violations-filters">
        <input
          type="text"
          placeholder="Search ID, bay, vehicle or zone..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
        />

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="All">All Statuses</option>
          <option value="Pending">Pending</option>
          <option value="Confirmed">Confirmed</option>
          <option value="Dismissed">Dismissed</option>
        </select>

        <select
          value={typeFilter}
          onChange={(e) => setTypeFilter(e.target.value)}
        >
          <option value="All">All Types</option>
          <option value="Long Occupancy">Long Occupancy</option>
          <option value="Reserved Bay Misuse">
            Reserved Bay Misuse
          </option>
        </select>
      </div>

      {/* Violations Table */}
      <div className="violations-table-container">
        <table className="violations-table">
          <thead>
            <tr>
              <th>Violation ID</th>
              <th>Parking Bay</th>
              <th>Vehicle</th>
              <th>Violation Type</th>
              <th>Detected At</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>

          <tbody>
            {filteredViolations.length > 0 ? (
              filteredViolations.map((violation) => (
                <tr key={violation.id}>
                  <td>{violation.id}</td>
                  <td>
                    <strong>{violation.bay}</strong>
                    <small>{violation.zone}</small>
                  </td>
                  <td>{violation.vehicle}</td>
                  <td>{violation.type}</td>
                  <td>{violation.detectedAt}</td>
                  <td>
                    <span
                      className={`violation-status ${violation.status.toLowerCase()}`}
                    >
                      {violation.status}
                    </span>
                  </td>
                  <td>
                    <button
                      className="review-button"
                      onClick={() => setSelectedViolation(violation)}
                    >
                      Review
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="7" className="empty-state">
                  No violations found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {/* Review Modal */}
      {selectedViolation && (
        <div
          className="violation-modal-overlay"
          onClick={() => setSelectedViolation(null)}
        >
          <div
            className="violation-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="violation-modal-header">
              <h2>Review Violation</h2>
              <button
                className="close-modal"
                onClick={() => setSelectedViolation(null)}
              >
                ×
              </button>
            </div>

            <div className="violation-details">
              <div>
                <span>Violation ID</span>
                <strong>{selectedViolation.id}</strong>
              </div>

              <div>
                <span>Violation Type</span>
                <strong>{selectedViolation.type}</strong>
              </div>

              <div>
                <span>Parking Bay</span>
                <strong>{selectedViolation.bay}</strong>
              </div>

              <div>
                <span>Parking Zone</span>
                <strong>{selectedViolation.zone}</strong>
              </div>

              <div>
                <span>Vehicle</span>
                <strong>{selectedViolation.vehicle}</strong>
              </div>

              <div>
                <span>Detection Time</span>
                <strong>{selectedViolation.detectedAt}</strong>
              </div>

              <div>
                <span>Occupancy Duration</span>
                <strong>{selectedViolation.duration}</strong>
              </div>

              <div>
                <span>Current Status</span>
                <strong>{selectedViolation.status}</strong>
              </div>
            </div>

            <p className="review-notice">
              Please verify the detection before confirming a violation.
              Confirming does not automatically issue a penalty.
            </p>

            {selectedViolation.status === "Pending" ? (
              <div className="review-actions">
                <button
                  className="dismiss-button"
                  onClick={() =>
                    updateViolationStatus(
                      selectedViolation.id,
                      "Dismissed"
                    )
                  }
                >
                  Dismiss
                </button>

                <button
                  className="confirm-button"
                  onClick={() =>
                    updateViolationStatus(
                      selectedViolation.id,
                      "Confirmed"
                    )
                  }
                >
                  Confirm Violation
                </button>
              </div>
            ) : (
              <p className="already-reviewed">
                This violation has already been reviewed.
              </p>
            )}
          </div>
        </div>
      )}
    </div>
  );
}

export default Violations;
