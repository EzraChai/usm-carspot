
import { useEffect, useMemo, useState } from "react";
import {
  getViolations,
  getViolationEvidenceUrl,
  reviewViolation,
} from "../services/api";
import "./Violations.css";

function formatDate(value) {
  if (!value) return "-";

  return new Date(value).toLocaleString();
}

function Violations() {
  const [violations, setViolations] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("All");
  const [selectedViolation, setSelectedViolation] = useState(null);
  const [remarks, setRemarks] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  async function loadViolations() {
    try {
      setLoading(true);
      setError("");

      const data = await getViolations();
      setViolations(data);
    } catch (err) {
      setError(err.message || "Failed to load violations.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadViolations();
  }, []);

  const filteredViolations = useMemo(() => {
    return violations.filter((violation) => {
      const keyword = search.toLowerCase();

      const matchesSearch =
        String(violation.id).includes(keyword) ||
        violation.bay_code.toLowerCase().includes(keyword) ||
        violation.zone_name.toLowerCase().includes(keyword) ||
        (violation.license_plate || "").toLowerCase().includes(keyword);

      const matchesStatus =
        statusFilter === "All" ||
        violation.review_status === statusFilter.toLowerCase();

      return matchesSearch && matchesStatus;
    });
  }, [violations, search, statusFilter]);

  const pendingCount = violations.filter(
    (v) => v.review_status === "pending"
  ).length;

  const confirmedCount = violations.filter(
    (v) => v.review_status === "confirmed"
  ).length;

  const dismissedCount = violations.filter(
    (v) => v.review_status === "dismissed"
  ).length;

  async function handleReview(newStatus) {
    if (!selectedViolation) return;

    try {
      setSaving(true);
      setError("");

      await reviewViolation(
        selectedViolation.id,
        newStatus,
        remarks
      );

      setSelectedViolation(null);
      setRemarks("");

      await loadViolations();
    } catch (err) {
      setError(err.message || "Failed to update violation.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="violations-page">
      <div className="violations-header">
        <div>
          <h1>Violations Management</h1>
          <p>Review and manage detected parking violations.</p>
        </div>
      </div>

      {error && (
        <div className="parking-error">{error}</div>
      )}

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

      <div className="violations-filters">
        <input
          type="text"
          placeholder="Search violation ID, bay or zone..."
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
      </div>

      <div className="violations-table-container">
        <table className="violations-table">
          <thead>
            <tr>
              <th>Violation ID</th>
              <th>Parking Bay</th>
              <th>Parking Zone</th>
              <th>Car Plate</th>
              <th>Violation Type</th>
              <th>Detected At</th>
              <th>Status</th>
              <th>Action</th>
            </tr>
          </thead>

          <tbody>
            {loading ? (
              <tr>
                <td colSpan="8" className="empty-state">
                  Loading violations...
                </td>
              </tr>
            ) : filteredViolations.length > 0 ? (
              filteredViolations.map((violation) => (
                <tr key={violation.id}>
                  <td>
                    V{String(violation.id).padStart(3, "0")}
                  </td>

                  <td>
                    <strong>{violation.bay_code}</strong>
                  </td>

                  <td>{violation.zone_name}</td>

                  <td>{violation.license_plate || "-"}</td>

                  <td>{violation.violation_type.replaceAll("_", " ")}</td>

                  <td>{formatDate(violation.detected_at)}</td>

                  <td>
                    <span
                      className={`violation-status ${violation.review_status}`}
                    >
                      {violation.review_status}
                    </span>
                  </td>

                  <td>
                    <button
                      className="review-button"
                      onClick={() => {
                        setSelectedViolation(violation);
                        setRemarks(violation.remarks || "");
                      }}
                    >
                      Review
                    </button>
                  </td>
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan="8" className="empty-state">
                  No violations found.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {selectedViolation && (
        <div
          className="violation-modal-overlay"
          onClick={() => !saving && setSelectedViolation(null)}
        >
          <div
            className="violation-modal"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="violation-modal-header">
              <h2>Review Violation</h2>

              <button
                className="close-modal"
                disabled={saving}
                onClick={() => setSelectedViolation(null)}
              >
                ×
              </button>
            </div>

            <div className="violation-details">
              <div>
                <span>Violation ID</span>
                <strong>
                  V{String(selectedViolation.id).padStart(3, "0")}
                </strong>
              </div>

              <div>
                <span>Violation Type</span>
                <strong>{selectedViolation.violation_type.replaceAll("_", " ")}</strong>
              </div>

              <div>
                <span>Parking Bay</span>
                <strong>{selectedViolation.bay_code}</strong>
              </div>

              <div>
                <span>Parking Zone</span>
                <strong>{selectedViolation.zone_name}</strong>
              </div>

              <div>
                <span>Car Plate</span>
                <strong>{selectedViolation.license_plate || "-"}</strong>
              </div>

              <div>
                <span>Detection Time</span>
                <strong>
                  {formatDate(selectedViolation.detected_at)}
                </strong>
              </div>

              <div>
                <span>Current Status</span>
                <strong>{selectedViolation.review_status}</strong>
              </div>
            </div>

            {selectedViolation.evidence_image_url ? (
              <div className="evidence-preview">
                <span>Submitted car photo</span>
                <img
                  alt={`Evidence for ${selectedViolation.bay_code}`}
                  src={getViolationEvidenceUrl(selectedViolation.id)}
                />
              </div>
            ) : selectedViolation.evidence_image_path ? (
              <div>
                <span>Evidence Image Path</span>
                <p>{selectedViolation.evidence_image_path}</p>
              </div>
            ) : null}

            <label className="remarks-label">
              Review Remarks
              <textarea
                value={remarks}
                onChange={(e) => setRemarks(e.target.value)}
                placeholder="Enter review remarks..."
                rows="3"
                disabled={saving}
              />
            </label>

            {selectedViolation.review_status === "pending" ? (
              <div className="review-actions">
                <button
                  className="dismiss-button"
                  disabled={saving}
                  onClick={() => handleReview("dismissed")}
                >
                  {saving ? "Saving..." : "Dismiss"}
                </button>

                <button
                  className="confirm-button"
                  disabled={saving}
                  onClick={() => handleReview("confirmed")}
                >
                  {saving ? "Saving..." : "Confirm Violation"}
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
