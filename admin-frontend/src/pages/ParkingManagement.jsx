import { useMemo, useState } from "react";
import "./ParkingManagement.css";

const initialZones = [
  {
    id: 1,
    name: "Engineering Zone A",
    description: "Engineering faculty parking area",
    type: "General",
    capacity: 80,
    status: "Active",
  },
  {
    id: 2,
    name: "Engineering Zone B",
    description: "Reserved parking area",
    type: "Reserved",
    capacity: 70,
    status: "Active",
  },
  {
    id: 3,
    name: "Main Zone A",
    description: "Main campus parking area",
    type: "General",
    capacity: 120,
    status: "Active",
  },
  {
    id: 4,
    name: "Residential Zone",
    description: "Residential parking area",
    type: "General",
    capacity: 100,
    status: "Active",
  },
];

const initialBays = [
  { id: "A001", zoneId: 1, type: "General", status: "Occupied" },
  { id: "A002", zoneId: 1, type: "General", status: "Available" },
  { id: "A003", zoneId: 1, type: "Accessible", status: "Available" },
  { id: "A004", zoneId: 1, type: "General", status: "Occupied" },
  { id: "B001", zoneId: 2, type: "Reserved", status: "Occupied" },
  { id: "B002", zoneId: 2, type: "Reserved", status: "Available" },
  { id: "C001", zoneId: 3, type: "General", status: "Available" },
  { id: "C002", zoneId: 3, type: "General", status: "Occupied" },
  { id: "D001", zoneId: 4, type: "General", status: "Available" },
  { id: "D002", zoneId: 4, type: "General", status: "Occupied" },
];

function ParkingManagement() {
  const [activeTab, setActiveTab] = useState("zones");

  const [zones, setZones] = useState(initialZones);
  const [bays, setBays] = useState(initialBays);

  const [search, setSearch] = useState("");
  const [selectedZone, setSelectedZone] = useState("all");

  const [showZoneForm, setShowZoneForm] = useState(false);
  const [editingZone, setEditingZone] = useState(null);

  const emptyForm = {
    name: "",
    description: "",
    type: "General",
    capacity: "",
  };

  const [zoneForm, setZoneForm] = useState(emptyForm);

  // Calculate summary statistics
  const totalBays = bays.length;

  const occupiedBays = bays.filter(
    (bay) => bay.status === "Occupied"
  ).length;

  const availableBays = bays.filter(
    (bay) => bay.status === "Available"
  ).length;

  const totalZones = zones.length;

  // Filter zones
  const filteredZones = useMemo(() => {
    return zones.filter((zone) =>
      `${zone.name} ${zone.description} ${zone.type}`
        .toLowerCase()
        .includes(search.toLowerCase())
    );
  }, [zones, search]);

  // Filter bays
  const filteredBays = useMemo(() => {
    return bays.filter((bay) => {
      const zone = zones.find((item) => item.id === bay.zoneId);

      const matchesSearch =
        `${bay.id} ${bay.type} ${bay.status} ${zone?.name || ""}`
          .toLowerCase()
          .includes(search.toLowerCase());

      const matchesZone =
        selectedZone === "all" ||
        bay.zoneId === Number(selectedZone);

      return matchesSearch && matchesZone;
    });
  }, [bays, zones, search, selectedZone]);

  function openAddZoneForm() {
    setEditingZone(null);
    setZoneForm(emptyForm);
    setShowZoneForm(true);
  }

  function openEditZoneForm(zone) {
    setEditingZone(zone);

    setZoneForm({
      name: zone.name,
      description: zone.description,
      type: zone.type,
      capacity: String(zone.capacity),
    });

    setShowZoneForm(true);
  }

  function handleSaveZone(event) {
    event.preventDefault();

    const capacity = Number(zoneForm.capacity);

    if (!zoneForm.name.trim() || !Number.isInteger(capacity) || capacity < 1) {
      return;
    }

    if (editingZone) {
      const existingBayCount = bays.filter(
        (bay) => bay.zoneId === editingZone.id
      ).length;

      if (capacity < existingBayCount) {
        alert(
          `Capacity cannot be lower than the existing ${existingBayCount} bays.`
        );
        return;
      }

      setZones((previous) =>
        previous.map((zone) =>
          zone.id === editingZone.id
            ? {
                ...zone,
                ...zoneForm,
                name: zoneForm.name.trim(),
                description: zoneForm.description.trim(),
                capacity,
              }
            : zone
        )
      );
    } else {
      const newZone = {
        id: Date.now(),
        name: zoneForm.name.trim(),
        description: zoneForm.description.trim(),
        type: zoneForm.type,
        capacity,
        status: "Active",
      };

      setZones((previous) => [...previous, newZone]);
    }

    setShowZoneForm(false);
    setZoneForm(emptyForm);
    setEditingZone(null);
  }

  function handleDeleteZone(zone) {
    const zoneBays = bays.filter(
      (bay) => bay.zoneId === zone.id
    );

    if (zoneBays.length > 0) {
      alert(
        "This zone still contains parking bays. Remove or reassign the bays before deleting the zone."
      );
      return;
    }

    if (!window.confirm(`Delete ${zone.name}?`)) {
      return;
    }

    setZones((previous) =>
      previous.filter((item) => item.id !== zone.id)
    );
  }

  const tabs = [
    { id: "zones", label: "Parking Zones" },
    { id: "bays", label: "Parking Bays" },
  ];

  return (
    <div className="parking-management">

      {/* Heading */}
      <div className="parking-heading">
        <div>
          <h2>Parking Management</h2>
          <p>Manage campus parking zones and individual parking bays.</p>
        </div>

        {activeTab === "zones" && (
          <button
            className="parking-primary-btn"
            onClick={openAddZoneForm}
          >
            + Add Zone
          </button>
        )}
      </div>

      {/* Summary */}
      <div className="parking-summary">

        <div className="parking-summary-card">
          <span>Total Zones</span>
          <strong>{totalZones}</strong>
        </div>

        <div className="parking-summary-card">
          <span>Total Bays</span>
          <strong>{totalBays}</strong>
        </div>

        <div className="parking-summary-card">
          <span>Available Bays</span>
          <strong className="available-text">
            {availableBays}
          </strong>
        </div>

        <div className="parking-summary-card">
          <span>Occupied Bays</span>
          <strong className="occupied-text">
            {occupiedBays}
          </strong>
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
            placeholder={`Search ${activeTab === "zones" ? "zones" : "parking bays"}...`}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />

          {activeTab === "bays" && (
            <select
              value={selectedZone}
              onChange={(event) => setSelectedZone(event.target.value)}
            >
              <option value="all">All Zones</option>

              {zones.map((zone) => (
                <option key={zone.id} value={zone.id}>
                  {zone.name}
                </option>
              ))}
            </select>
          )}

        </div>

        {/* Parking Zones */}
        {activeTab === "zones" && (
          <div className="parking-table-wrapper">
            <table className="parking-table">

              <thead>
                <tr>
                  <th>Zone Name</th>
                  <th>Description</th>
                  <th>Zone Type</th>
                  <th>Capacity</th>
                  <th>Registered Bays</th>
                  <th>Status</th>
                  <th>Actions</th>
                </tr>
              </thead>

              <tbody>
                {filteredZones.map((zone) => {
                  const registeredBays = bays.filter(
                    (bay) => bay.zoneId === zone.id
                  ).length;

                  return (
                    <tr key={zone.id}>
                      <td><strong>{zone.name}</strong></td>
                      <td>{zone.description}</td>
                      <td>{zone.type}</td>
                      <td>{zone.capacity}</td>
                      <td>{registeredBays}</td>

                      <td>
                        <span className="parking-status active">
                          {zone.status}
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

                          <button
                            className="small-delete-btn"
                            onClick={() => handleDeleteZone(zone)}
                          >
                            Delete
                          </button>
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
                  <th>Detection Source</th>
                </tr>
              </thead>

              <tbody>
                {filteredBays.map((bay) => {
                  const zone = zones.find(
                    (item) => item.id === bay.zoneId
                  );

                  return (
                    <tr key={bay.id}>
                      <td><strong>{bay.id}</strong></td>
                      <td>{zone?.name || "Unknown Zone"}</td>
                      <td>{bay.type}</td>

                      <td>
                        <span
                          className={`parking-status ${bay.status.toLowerCase()}`}
                        >
                          {bay.status}
                        </span>
                      </td>

                      <td>
                        <span className="detection-label">
                          YOLOv8
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>

            </table>
          </div>
        )}

        {/* Empty State */}
        {(
          activeTab === "zones"
            ? filteredZones.length
            : filteredBays.length
        ) === 0 && (
          <div className="parking-empty">
            No matching records found.
          </div>
        )}

      </div>

      {/* Zone Form Modal */}
      {showZoneForm && (
        <div className="parking-modal-overlay">

          <form
            className="parking-modal"
            onSubmit={handleSaveZone}
          >

            <h3>
              {editingZone ? "Edit Parking Zone" : "Add Parking Zone"}
            </h3>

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
              placeholder="e.g. Engineering Zone C"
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

            <label>Zone Type</label>
            <select
              value={zoneForm.type}
              onChange={(event) =>
                setZoneForm({
                  ...zoneForm,
                  type: event.target.value,
                })
              }
            >
              <option value="General">General</option>
              <option value="Reserved">Reserved</option>
              <option value="Mixed">Mixed</option>
            </select>

            <label>Zone Capacity</label>
            <input
              required
              type="number"
              min="1"
              value={zoneForm.capacity}
              onChange={(event) =>
                setZoneForm({
                  ...zoneForm,
                  capacity: event.target.value,
                })
              }
              placeholder="Enter maximum bay capacity"
            />

            <div className="parking-modal-actions">

              <button
                type="button"
                className="cancel-btn"
                onClick={() => setShowZoneForm(false)}
              >
                Cancel
              </button>

              <button
                type="submit"
                className="parking-primary-btn"
              >
                {editingZone ? "Save Changes" : "Create Zone"}
              </button>

            </div>

          </form>
        </div>
      )}

    </div>
  );
}

export default ParkingManagement;
