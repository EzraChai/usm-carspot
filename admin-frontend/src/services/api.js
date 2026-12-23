
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL;

// General API request function
async function apiRequest(endpoint, options = {}) {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, {
    ...options,
    credentials: "include",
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

export function getAdminSession() {
  return apiRequest("/auth/session");
}

export function loginAdmin(email, password) {
  return apiRequest("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}

export function logoutAdmin() {
  return apiRequest("/auth/logout", { method: "POST" });
}

// ---- GET response cache ----
// The API is rate-limited; pages re-fetch the same read-only data on
// every mount (the Topbar health check alone fires 3 requests per
// route change). Responses are cached for a short TTL, concurrent
// identical requests share one in-flight promise, and any successful
// mutation clears the cache so reloads always see fresh data.

const cache = new Map();

const DEFAULT_TTL_MS = 10000;

const CACHE_TTL = [
  [/^\/health(\/|$)/, 30000],
  [/^\/analytics\/live/, 10000],
  [/^\/analytics\/history/, 15000],
  [/^\/analytics/, 30000],
  [/^\/parking-bays\/types/, 60000],
  [/^\/zones\//, 15000],
];

function cacheTtl(endpoint) {
  for (const [pattern, ttl] of CACHE_TTL) {
    if (pattern.test(endpoint)) {
      return ttl;
    }
  }

  return DEFAULT_TTL_MS;
}

async function cachedGet(endpoint) {
  const ttl = cacheTtl(endpoint);
  const now = Date.now();
  const entry = cache.get(endpoint);

  if (entry && now < entry.expires) {
    return entry.promise;
  }

  // A failed request is evicted so the next call can retry.
  const promise = apiRequest(endpoint).catch((err) => {
    cache.delete(endpoint);
    throw err;
  });

  cache.set(endpoint, { promise, expires: now + ttl });

  return promise;
}

function clearCache() {
  cache.clear();
}

// Mutations go through here so the cache is always invalidated.
async function mutatingRequest(endpoint, options) {
  const result = await apiRequest(endpoint, options);
  clearCache();
  return result;
}

// Dashboard overview
export function getOverview() {
  return cachedGet("/analytics/overview");
}

// Analytics grouped by zone
export function getZoneAnalytics() {
  return cachedGet("/analytics/zones");
}

// Historical hourly occupancy
export function getHourlyHistory(days = 7, zoneId = null) {
  const params = new URLSearchParams({ days: String(days) });

  if (zoneId !== null) {
    params.append("zone_id", String(zoneId));
  }

  return cachedGet(`/analytics/history/hourly?${params.toString()}`);
}

// Live occupancy per parking place (from the detection pipeline)
export function getLiveOccupancy() {
  return cachedGet("/analytics/live");
}

// Live per-bay occupancy of one parking place
export function getLivePlaceBays(locationId) {
  return cachedGet(`/analytics/live/${locationId}`);
}

// Get all parking zones
export function getParkingZones() {
  return cachedGet("/zones/");
}

// Create a parking zone
export function createParkingZone(data) {
  return mutatingRequest("/zones/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// Update a parking zone
export function updateParkingZone(zoneId, data) {
  return mutatingRequest(`/zones/${zoneId}`, {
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

  return cachedGet(`/parking-bays/${query ? `?${query}` : ""}`);
}

// Get available bay categories
export function getBayTypes() {
  return cachedGet("/parking-bays/types");
}

// Create a parking bay
export function createParkingBay(data) {
  return mutatingRequest("/parking-bays/", {
    method: "POST",
    body: JSON.stringify(data),
  });
}

// Update a parking bay
export function updateParkingBay(bayId, data) {
  return mutatingRequest(`/parking-bays/${bayId}`, {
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

  return cachedGet(`/violations/${query ? `?${query}` : ""}`);
}

export function getViolationEvidenceUrl(violationId) {
  return `${API_BASE_URL}/violations/${violationId}/evidence`;
}

export function reviewViolation(violationId, reviewStatus, remarks = "") {
  const params = new URLSearchParams({
    review_status: reviewStatus,
  });

  if (remarks.trim()) {
    params.append("remarks", remarks.trim());
  }

  return mutatingRequest(
    `/violations/${violationId}/review?${params.toString()}`,
    { method: "PATCH" }
  );
}

// Get persisted administration settings
export function getSystemSettings() {
  return cachedGet("/settings/");
}

// Update administration settings
export function updateSystemSettings(data) {
  return mutatingRequest("/settings/", {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

// Live backend, database and detection status
export async function getSystemStatus() {
  const [api, database, scheduler] = await Promise.allSettled([
    cachedGet("/health"),
    cachedGet("/health/database"),
    cachedGet("/health/scheduler"),
  ]);

  const ok = (result, check) =>
    result.status === "fulfilled" && check(result.value);

  return {
    api: ok(api, (value) => value.status === "ok"),
    database: ok(
      database,
      (value) => value.database === "connected"
    ),
    scheduler: ok(scheduler, (value) => value.running === true),
  };
}
