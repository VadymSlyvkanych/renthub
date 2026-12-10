// Thin client for the RentHub REST API: JWT storage, automatic token refresh,
// unified errors. The backend always answers errors as {"error": CODE, "detail": ...}.

const API_BASE = "/api/v1";
const STORAGE_KEY = "renthub.session";

export class ApiError extends Error {
  constructor(status, code, detail) {
    super(typeof detail === "string" ? detail : code);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

// ---------- session (tokens + current user) ----------

// Fired whenever the user logs in or out (also when the session just expires).
export const SESSION_EVENT = "renthub:session";

export const session = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
    } catch {
      return null;
    }
  },
  save(data) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(data));
    window.dispatchEvent(new Event(SESSION_EVENT));
  },
  // Also called when a token refresh fails: the page learns about it by the event.
  clear() {
    localStorage.removeItem(STORAGE_KEY);
    window.dispatchEvent(new Event(SESSION_EVENT));
  },
  get user() {
    return this.get()?.user ?? null;
  },
  hasRole(role) {
    return Boolean(this.user?.roles?.includes(role));
  },
};

// ---------- HTTP ----------

function buildUrl(path, query) {
  const url = new URL(API_BASE + path, window.location.origin);
  for (const [key, value] of Object.entries(query ?? {})) {
    if (value === undefined || value === null || value === "") continue;
    if (Array.isArray(value)) value.forEach((item) => url.searchParams.append(key, item));
    else url.searchParams.set(key, value);
  }
  return url;
}

let refreshInFlight = null;

// Exchange the refresh token for a new pair once, even if several requests got 401.
function refreshTokens() {
  const current = session.get();
  if (!current?.refresh) return Promise.resolve(false);
  refreshInFlight ??= fetch(`${API_BASE}/auth/refresh/`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "application/json" },
    body: JSON.stringify({ refresh: current.refresh }),
  })
    .then(async (response) => {
      if (!response.ok) {
        session.clear();
        return false;
      }
      const data = await response.json();
      session.save({ ...current, access: data.access, refresh: data.refresh ?? current.refresh });
      return true;
    })
    .catch(() => false)
    .finally(() => {
      refreshInFlight = null;
    });
  return refreshInFlight;
}

async function request(method, path, { body, query, auth = true, retry = true } = {}) {
  const headers = { Accept: "application/json" };
  // FormData (file upload): the browser sets the multipart Content-Type with its boundary.
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) headers["Content-Type"] = "application/json";
  const current = session.get();
  if (auth && current?.access) headers.Authorization = `Bearer ${current.access}`;

  let response;
  try {
    response = await fetch(buildUrl(path, query), {
      method,
      headers,
      body: body === undefined || isForm ? body : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "NETWORK_ERROR", "Нет соединения с сервером");
  }

  if (response.status === 401 && auth && current?.access && retry && (await refreshTokens())) {
    return request(method, path, { body, query, auth, retry: false });
  }
  if (response.status === 204) return null;

  const data = await response.json().catch(() => null);
  if (!response.ok) {
    throw new ApiError(response.status, data?.error ?? `HTTP_${response.status}`, data?.detail);
  }
  return data;
}

// ---------- endpoints ----------

export const api = {
  // auth
  // login: email or username
  async login(login, password) {
    const data = await request("POST", "/auth/login/", { body: { login, password }, auth: false });
    session.save({ access: data.access, refresh: data.refresh, user: data.user });
    return data.user;
  },
  register: (payload) => request("POST", "/auth/register/", { body: payload, auth: false }),
  suggestUsername: (email) =>
    request("GET", "/auth/username-suggestion/", { query: { email }, auth: false }),
  async logout() {
    const current = session.get();
    try {
      if (current?.refresh) await request("POST", "/auth/logout/", { body: { refresh: current.refresh } });
    } finally {
      session.clear();
    }
  },

  // listings
  listings: (query) => request("GET", "/listings/", { query }),
  listing: (id) => request("GET", `/listings/${id}/`),
  myListings: (query) => request("GET", "/listings/my/", { query }),
  createListing: (payload) => request("POST", "/listings/", { body: payload }),
  updateListing: (id, payload) => request("PATCH", `/listings/${id}/`, { body: payload }),
  setAvailability: (id, isActive) =>
    request("PATCH", `/listings/${id}/availability/`, { body: { is_active: isActive } }),
  uploadPhoto(listingId, file) {
    const form = new FormData();
    form.append("image", file);
    return request("POST", `/listings/${listingId}/photos/`, { body: form });
  },
  deletePhoto: (listingId, photoId) => request("DELETE", `/listings/${listingId}/photos/${photoId}/`),
  setPhotoOrder: (listingId, photoIds) =>
    request("PUT", `/listings/${listingId}/photos/order/`, { body: { photo_ids: photoIds } }),

  // reservations
  book: (payload) => request("POST", "/reservations/", { body: payload }),
  bookedDates: (listingId) =>
    request("GET", "/reservations/booked-dates/", { query: { listing_id: listingId } }),
  myBookings: (query) => request("GET", "/reservations/my/", { query }),
  incoming: (query) => request("GET", "/reservations/incoming/", { query }),
  setBookingStatus: (id, status) =>
    request("PATCH", `/reservations/${id}/status/`, { body: { status } }),

  // reviews
  reviews: (listingId, query) =>
    request("GET", "/reviews/", { query: { listing_id: listingId, ...query } }),
  createReview: (payload) => request("POST", "/reviews/", { body: payload }),

  // analytics
  popularSearches: () => request("GET", "/analytics/popular-searches/", { query: { page_size: 8 } }),
};
