
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// General API request function
async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    let message = `API request failed: ${response.status}`;

    try {
      const errorData = await response.json();
      message = errorData.detail || message;
    } catch {
      // Keep the default error message.
    }

    throw new Error(message);
  }

  if (response.status === 204) {
    return null;
  }

  return response.json();
}

// Dashboard overview
export function getOverview() {
  return apiRequest("/analytics/overview");
}

// Analytics grouped by zone
export function getZoneAnalytics() {
  return apiRequest("/analytics/zones");
}

// Historical hourly occupancy
export function getHourlyHistory(days = 7, zoneId = null) {
  const params = new URLSearchParams({ days: String(days) });

  if (zoneId !== null) {
    params.append("zone_id", String(zoneId));
  }

  return apiRequest(`/analytics/history/hourly?${params.toString()}`);
}

// Get all parking zones
export function getParkingZones() {
  return apiRequest("/zones/");
}

// Create a parking zone
export function createParkingZone(data) {
  return apiRequest("/zones/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// Update a parking zone
export function updateParkingZone(zoneId, data) {
  return apiRequest(`/zones/${zoneId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

// Get parking bays, optionally filtered by zone
export function getParkingBays(zoneId = null) {
  const params = new URLSearchParams();

  if (zoneId !== null) {
    params.append("zone_id", String(zoneId));
  }

  const query = params.toString();

  return apiRequest(
    `/parking-bays/${query ? `?${query}` : ""}`
  );
}

// Get available bay categories
export function getBayTypes() {
  return apiRequest("/parking-bays/types");
}

// Create a parking bay
export function createParkingBay(data) {
  return apiRequest("/parking-bays/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// Update a parking bay
export function updateParkingBay(bayId, data) {
  return apiRequest(`/parking-bays/${bayId}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}


export function getViolations(reviewStatus = null) {
  const params = new URLSearchParams();

  if (reviewStatus) {
    params.append("review_status", reviewStatus);
  }

  const query = params.toString();

  return apiRequest(`/violations/${query ? `?${query}` : ""}`);
}

export function reviewViolation(violationId, reviewStatus, remarks = "") {
  const params = new URLSearchParams({
    review_status: reviewStatus,
  });

  if (remarks.trim()) {
    params.append("remarks", remarks.trim());
  }

  return apiRequest(
    `/violations/${violationId}/review?${params.toString()}`,
    { method: "PATCH" }
  );
}
