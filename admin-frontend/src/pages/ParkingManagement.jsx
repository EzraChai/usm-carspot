import { useEffect, useMemo, useState } from "react";
import { Eye } from "lucide-react";
import {
  getParkingZones,
  getParkingBays,
  getBayTypes,
  createParkingZone,
  updateParkingZone,
  createParkingBay,
  updateParkingBay,
  getLiveOccupancy,
} from "../services/api";
import LiveLotView from "../components/LiveLotView";
import "./ParkingManagement.css";

function ParkingManagement() {
  const [activeTab, setActiveTab] = useState("zones");

  const [zones, setZones] = useState([]);
  const [bays, setBays] = useState([]);
  const [bayTypes, setBayTypes] = useState([]);
  const [livePlaces, setLivePlaces] = useState([]);
  const [selectedPlace, setSelectedPlace] = useState(null);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [search, setSearch] = useState("");
  const [selectedZone, setSelectedZone] = useState("all");

  const [showZoneForm, setShowZoneForm] = useState(false);
  const [editingZone, setEditingZone] = useState(null);

  const emptyForm = {
    name: "",
    description: "",
  };

  const [zoneForm, setZoneForm] = useState(emptyForm);
  const [saving, setSaving] = useState(false);
  const [showBayForm, setShowBayForm] = useState(false);
  const [editingBay, setEditingBay] = useState(null);

  const emptyBayForm = {
    zone_id: "",
    bay_type_id: "",
    bay_code: "",
  };

  const [bayForm, setBayForm] = useState(emptyBayForm);

  // Load database records
  async function loadParkingData() {
    setLoading(true);
    setError("");

    try {
      const [zoneData, bayData, typeData, liveData] = await Promise.all([
        getParkingZones(),
        getParkingBays(),
        getBayTypes(),
        getLiveOccupancy().catch(() => ({ places: [] })),
      ]);

      setZones(zoneData);
      setBays(bayData);
      setBayTypes(typeData);
      setLivePlaces(liveData.places || []);
    } catch (err) {
      setError(err.message || "Failed to load parking data.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadParkingData();
  }, []);

  // Only count active zones and bays
  const activeZones = zones.filter((zone) => zone.is_active);
  const activeBays = bays.filter((bay) => bay.is_active);

  const totalZones = activeZones.length;
  const totalBays = activeBays.length;

  const occupiedBays = activeBays.filter(
    (bay) => bay.current_status === "occupied",
  ).length;

  const availableBays = activeBays.filter(
    (bay) => bay.current_status === "free",
  ).length;

  // Search zones
  const filteredZones = useMemo(() => {
    return zones.filter((zone) =>
      `${zone.name} ${zone.description || ""}`
        .toLowerCase()
        .includes(search.toLowerCase()),
    );
  }, [zones, search]);

  // Search and filter bays
  const filteredBays = useMemo(() => {
    return activeBays.filter((bay) => {
      const zone = zones.find((item) => item.id === bay.zone_id);
      const bayType = bayTypes.find((item) => item.id === bay.bay_type_id);

      const status =
        bay.current_status === "occupied" ? "Occupied" : "Available";

      const matchesSearch =
        `${bay.bay_code} ${bayType?.name || ""} ${status} ${zone?.name || ""}`
          .toLowerCase()
          .includes(search.toLowerCase());

      const matchesZone =
        selectedZone === "all" || bay.zone_id === Number(selectedZone);

      return matchesSearch && matchesZone;
    });
  }, [activeBays, zones, bayTypes, search, selectedZone]);

  function openAddZoneForm() {
    setEditingZone(null);
    setZoneForm(emptyForm);
    setShowZoneForm(true);
  }

  // Live detection places are matched to zones by name.
  function livePlaceForZone(zone) {
    return livePlaces.find(
      (place) =>
        place.name.trim().toLowerCase() === zone.name.trim().toLowerCase(),
    );
  }

  function openZoneView(zone) {
    const place = livePlaceForZone(zone);

    if (!place) {
      setError(`No live detection data is available for ${zone.name}.`);
      return;
    }

    setError("");
    setSelectedPlace({
      locationId: place.location_id,
      name: place.name,
      zoneName: zone.name,
    });
  }

  function openEditZoneForm(zone) {
    setEditingZone(zone);

    setZoneForm({
      name: zone.name,
      description: zone.description || "",
    });

    setShowZoneForm(true);
  }

  async function handleSaveZone(event) {
    event.preventDefault();

    if (!zoneForm.name.trim()) {
      return;
    }

    setSaving(true);
    setError("");

    try {
      const data = {
        name: zoneForm.name.trim(),
        description: zoneForm.description.trim() || null,
      };

      if (editingZone) {
        await updateParkingZone(editingZone.id, data);
      } else {
        await createParkingZone(data);
      }

      setShowZoneForm(false);
      setZoneForm(emptyForm);
      setEditingZone(null);

      await loadParkingData();
    } catch (err) {
      setError(err.message || "Failed to save parking zone.");
    } finally {
      setSaving(false);
    }
  }

  async function handleDeactivateZone(zone) {
    if (
      !window.confirm(
        `Deactivate ${zone.name}? This zone will no longer be active.`,
      )
    ) {
      return;
    }

    setError("");

    try {
      await updateParkingZone(zone.id, {
        is_active: false,
      });

      await loadParkingData();
    } catch (err) {
      setError(err.message || "Failed to deactivate zone.");
    }
  }

  function openAddBayForm() {
    setEditingBay(null);

    setBayForm({
      ...emptyBayForm,
      zone_id: activeZones[0]?.id?.toString() || "",
      bay_type_id: bayTypes[0]?.id?.toString() || "",
    });

    setShowBayForm(true);
  }

  function openEditBayForm(bay) {
    setEditingBay(bay);

    setBayForm({
      zone_id: String(bay.zone_id),
      bay_type_id: String(bay.bay_type_id),
      bay_code: bay.bay_code,
    });

    setShowBayForm(true);
  }

  async function handleSaveBay(event) {
    event.preventDefault();

    if (!bayForm.zone_id || !bayForm.bay_type_id || !bayForm.bay_code.trim()) {
      return;
    }

    setSaving(true);
    setError("");

    try {
      const data = {
        zone_id: Number(bayForm.zone_id),
        bay_type_id: Number(bayForm.bay_type_id),
        bay_code: bayForm.bay_code.trim(),
      };

      if (editingBay) {
        await updateParkingBay(editingBay.id, data);
      } else {
        await createParkingBay(data);
      }

      setShowBayForm(false);
      setEditingBay(null);
      setBayForm(emptyBayForm);

      await loadParkingData();
    } catch (err) {
      setError(err.message || "Failed to save parking bay.");
    } finally {
      setSaving(false);
    }
  }

  const tabs = [
    { id: "zones", label: "Parking Zones" },
    { id: "bays", label: "Parking Bays" },
  ];

  // Live bay availability view for one parking zone.
  if (selectedPlace) {
    return (
      <div className="parking-management">
        <LiveLotView
          locationId={selectedPlace.locationId}
          name={selectedPlace.name}
          zoneName={selectedPlace.zoneName}
          onBack={() => setSelectedPlace(null)}
        />
      </div>
    );
  }

  return (
    <div className="parking-management">
      {/* Heading */}
      <div className="parking-heading">
        <div>
          <h2>Parking Management</h2>
          <p>Manage campus parking zones and individual parking bays.</p>
        </div>

        {activeTab === "zones" ? (
          <button className="parking-primary-btn" onClick={openAddZoneForm}>
            + Add Zone
          </button>
        ) : (
          <button className="parking-primary-btn" onClick={openAddBayForm}>
            + Add Bay
          </button>
        )}
      </div>

      {/* Error message */}
      {error && <div className="parking-error">{error}</div>}

      {/* Summary */}
      <div className="parking-summary">
        <div className="parking-summary-card">
          <span>Active Zones</span>
          <strong>{totalZones}</strong>
        </div>

        <div className="parking-summary-card">
          <span>Total Bays</span>
          <strong>{totalBays}</strong>
        </div>

        <div className="parking-summary-card">
          <span>Available Bays</span>
          <strong className="available-text">{availableBays}</strong>
        </div>

        <div className="parking-summary-card">
          <span>Occupied Bays</span>
          <strong className="occupied-text">{occupiedBays}</strong>
        </div>
      </div>

      {/* Main Card */}
      <div className="parking-card">
        {/* Tabs */}
        <div className="parking-tabs">
          {tabs.map((tab) => (
            <button
              key={tab.id}
              className={`parking-tab ${
                activeTab === tab.id ? "selected" : ""
              }`}
              onClick={() => {
                setActiveTab(tab.id);
                setSearch("");
                setSelectedZone("all");
              }}
            >
              {tab.label}
            </button>
          ))}
        </div>

        {/* Toolbar */}
        <div className="parking-toolbar">
          <input
            type="text"
            placeholder={`Search ${
              activeTab === "zones" ? "zones" : "parking bays"
            }...`}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          {activeTab === "bays" && (
            <select
              value={selectedZone}
              onChange={(event) => setSelectedZone(event.target.value)}
            >
              <option value="all">All Zones</option>

              {activeZones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {zone.name}
                </option>
              ))}
            </select>
          )}
        </div>

        {/* Loading */}
        {loading && (
          <div className="parking-empty">Loading parking data...</div>
        )}

        {!loading && (
          <>
            {/* Parking Zones */}
            {activeTab === "zones" && (
              <div className="parking-table-wrapper">
                <table className="parking-table">
                  <thead>
                    <tr>
                      <th>Zone Name</th>
                      <th>Description</th>
                      <th>Registered Bays</th>
                      <th>Status</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredZones.map((zone) => {
                      const registeredBays = activeBays.filter(
                        (bay) => bay.zone_id === zone.id,
                      ).length;

                      const livePlace = livePlaceForZone(zone);

                      return (
                        <tr key={zone.id}>
                          <td>
                            {livePlace ? (
                              <button
                                className="zone-link"
                                title="View live parking availability"
                                onClick={() => openZoneView(zone)}
                              >
                                {zone.name}
                              </button>
                            ) : (
                              <strong>{zone.name}</strong>
                            )}
                          </td>
                          <td>{zone.description || "-"}</td>
                          <td>{registeredBays}</td>

                          <td>
                            <span
                              className={`parking-status ${
                                zone.is_active ? "active" : "inactive"
                              }`}
                            >
                              {zone.is_active ? "Active" : "Inactive"}
                            </span>
                          </td>

                          <td>
                            <div className="parking-actions">
                              <button
                                className="small-action-btn"
                                onClick={() => openEditZoneForm(zone)}
                              >
                                Edit
                              </button>

                              {zone.is_active && (
                                <button
                                  className="small-delete-btn"
                                  onClick={() => handleDeactivateZone(zone)}
                                >
                                  Deactivate
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* Parking Bays */}
            {activeTab === "bays" && (
              <div className="parking-table-wrapper">
                <table className="parking-table">
                  <thead>
                    <tr>
                      <th>Bay ID</th>
                      <th>Parking Zone</th>
                      <th>Bay Type</th>
                      <th>Occupancy Status</th>
                      <th>Status Source</th>
                      <th>Actions</th>
                    </tr>
                  </thead>

                  <tbody>
                    {filteredBays.map((bay) => {
                      const zone = zones.find(
                        (item) => item.id === bay.zone_id,
                      );

                      const bayType = bayTypes.find(
                        (item) => item.id === bay.bay_type_id,
                      );

                      const status =
                        bay.current_status === "occupied"
                          ? "Occupied"
                          : "Available";

                      return (
                        <tr key={bay.id}>
                          <td>
                            <strong>{bay.bay_code}</strong>
                          </td>
                          <td>{zone?.name || "Unknown Zone"}</td>
                          <td>{bayType?.name || "Unknown"}</td>

                          <td>
                            <span
                              className={`parking-status ${status.toLowerCase()}`}
                            >
                              {status}
                            </span>
                          </td>

                          <td>
                            <span className="detection-label">Database</span>
                          </td>

                          <td>
                            <button
                              className="small-action-btn"
                              onClick={() => openEditBayForm(bay)}
                            >
                              Edit
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {/* Empty State */}
            {(activeTab === "zones"
              ? filteredZones.length
              : filteredBays.length) === 0 && (
              <div className="parking-empty">No matching records found.</div>
            )}
          </>
        )}
      </div>

      {/* Zone Form Modal */}
      {showZoneForm && (
        <div className="parking-modal-overlay">
          <form className="parking-modal" onSubmit={handleSaveZone}>
            <h3>{editingZone ? "Edit Parking Zone" : "Add Parking Zone"}</h3>

            <p>Configure the parking zone information.</p>

            <label>Zone Name</label>
            <input
              required
              value={zoneForm.name}
              onChange={(event) =>
                setZoneForm({
                  ...zoneForm,
                  name: event.target.value,
                })
              }
              placeholder="e.g. Indah Kembara"
            />

            <label>Description</label>
            <input
              value={zoneForm.description}
              onChange={(event) =>
                setZoneForm({
                  ...zoneForm,
                  description: event.target.value,
                })
              }
              placeholder="Enter zone description"
            />

            <div className="parking-modal-actions">
              <button
                type="button"
                className="cancel-btn"
                onClick={() => {
                  setShowZoneForm(false);
                  setZoneForm(emptyForm);
                  setEditingZone(null);
                }}
                disabled={saving}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="parking-primary-btn"
                disabled={saving}
              >
                {saving
                  ? "Saving..."
                  : editingZone
                    ? "Save Changes"
                    : "Create Zone"}
              </button>
            </div>
          </form>
        </div>
      )}

      {/* Bay Form Modal */}
      {showBayForm && (
        <div className="parking-modal-overlay">
          <form className="parking-modal" onSubmit={handleSaveBay}>
            <h3>{editingBay ? "Edit Parking Bay" : "Add Parking Bay"}</h3>

            <p>Configure the parking bay information.</p>

            <label>Parking Zone</label>
            <select
              required
              value={bayForm.zone_id}
              onChange={(event) =>
                setBayForm({
                  ...bayForm,
                  zone_id: event.target.value,
                })
              }
            >
              <option value="">Select a zone</option>

              {activeZones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {zone.name}
                </option>
              ))}
            </select>

            <label>Bay Category</label>
            <select
              required
              value={bayForm.bay_type_id}
              onChange={(event) =>
                setBayForm({
                  ...bayForm,
                  bay_type_id: event.target.value,
                })
              }
            >
              <option value="">Select a category</option>

              {bayTypes.map((type) => (
                <option key={type.id} value={type.id}>
                  {type.name}
                </option>
              ))}
            </select>

            <label>Bay Code</label>
            <input
              required
              maxLength={30}
              value={bayForm.bay_code}
              onChange={(event) =>
                setBayForm({
                  ...bayForm,
                  bay_code: event.target.value,
                })
              }
              placeholder="e.g. A04"
            />

            <div className="parking-modal-actions">
              <button
                type="button"
                className="cancel-btn"
                disabled={saving}
                onClick={() => {
                  setShowBayForm(false);
                  setEditingBay(null);
                  setBayForm(emptyBayForm);
                }}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="parking-primary-btn"
                disabled={saving}
              >
                {saving
                  ? "Saving..."
                  : editingBay
                    ? "Save Changes"
                    : "Create Bay"}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}

export default ParkingManagement;
