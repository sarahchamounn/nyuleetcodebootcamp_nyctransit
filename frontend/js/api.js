// Thin wrapper around our own backend. The frontend never calls the MTA directly.
import { authHeader } from "./auth.js";
import { getLang } from "./i18n.js";

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

async function request(path, { method = "GET", body, auth = false } = {}) {
  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (auth) {
    const value = await authHeader();
    if (!value) throw new ApiError("Not signed in", 401);
    headers.Authorization = value;
  }
  const response = await fetch(`/api/${path}`, {
    method, headers, body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 204) return null;
  let data = null;
  try { data = await response.json(); } catch { /* non-JSON error page */ }
  if (!response.ok) throw new ApiError((data && data.error) || response.statusText, response.status);
  return data;
}

const q = (params) => new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== "")).toString();

export const api = {
  status: () => request("status"),
  health: () => request("health"),
  map: () => request("map"),
  alerts: (params = {}) => request(`alerts?${q({ lang: getLang(), ...params })}`),
  stations: (query) => request(`stations?${q({ q: query })}`),
  nearby: (lat, lon) => request(`stations/nearby?${q({ lat, lon, limit: 6 })}`),
  arrivals: (stop) => request(`arrivals?${q({ stop, limit: 6 })}`),
  accessibility: (params = {}) => request(`accessibility?${q(params)}`),
  route: (from, to) => request(`route?${q({ from, to })}`),
  busArrivals: (stop) => request(`bus/arrivals?${q({ stop })}`),
  routes: () => request("routes"),
  me: () => request("me", { auth: true }),
  updateMe: (body) => request("me", { method: "PATCH", body, auth: true }),
  favorites: () => request("me/favorites", { auth: true }),
  addFavorite: (body) => request("me/favorites", { method: "POST", body, auth: true }),
  removeFavorite: (id) => request(`me/favorites/${id}`, { method: "DELETE", auth: true }),
  myAlerts: () => request(`me/alerts?${q({ lang: getLang() })}`, { auth: true }),
};
