// Interactive subway map (Leaflet). Lines and stations come from /api/map in one request.
import { api } from "./api.js";
import { t } from "./i18n.js";
import { bullet, bullets, errorBox, esc, routeColor, statusPill } from "./ui.js";

const NYC = [40.7484, -73.9605];
let mapInstance = null;

export async function mapView(main, params, ctx) {
  main.classList.add("full");
  main.innerHTML = `
    <div class="map-wrap">
      <aside class="map-side">
        <h1>${esc(t("map.title"))}</h1>
        <p class="muted small">${esc(t("map.help"))}</p>
        <div class="line-toggles" id="line-toggles"></div>
        <div class="legend">
          <div class="legend-row"><span class="legend-dot" style="border-color:#121a2b"></span>${esc(t("map.stationLegend"))}</div>
          <div class="legend-row"><span class="legend-dot"></span>${esc(t("map.outageLegend"))}</div>
        </div>
        <button class="btn" id="near-me" type="button">📍 ${esc(t("map.nearMe"))}</button>
        <div id="nearby" style="margin-top:1rem"></div>
        <div id="line-status" style="margin-top:1rem"></div>
      </aside>
      <div id="map" role="region" aria-label="${esc(t("map.title"))}"></div>
    </div>`;
  ctx.onLeave(() => {
    main.classList.remove("full");
    if (mapInstance) { mapInstance.remove(); mapInstance = null; }
  });

  if (!window.L) await new Promise((resolve) => window.addEventListener("load", resolve, { once: true }));
  const L = window.L;
  mapInstance = L.map("map", { zoomControl: true }).setView(NYC, 12);
  L.tileLayer("https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png", {
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/">CARTO</a>',
    maxZoom: 19,
  }).addTo(mapInstance);

  let data, status;
  try {
    [data, status] = await Promise.all([api.map(), api.status()]);
  } catch (err) {
    main.querySelector(".map-side").insertAdjacentHTML("beforeend", errorBox(err));
    return;
  }
  const byId = new Map(data.stations.map((s) => [s.stop_id, s]));
  const outages = new Set(data.stations_with_outages);
  const statusById = new Map(status.lines.map((l) => [l.route_id, l]));
  const layers = new Map();

  for (const line of data.lines) {
    const coords = line.stations.map((id) => byId.get(id)).filter(Boolean).map((s) => [s.lat, s.lon]);
    if (coords.length < 2) continue;
    const layer = L.polyline(coords, { color: routeColor(line.route_id, line.color), weight: 5, opacity: 0.85 }).addTo(mapInstance);
    layer.bindTooltip(`${line.name} · ${t(`sev.${statusById.get(line.route_id)?.status || "Good service"}`)}`, { sticky: true });
    layers.set(line.route_id, layer);
  }

  const stationLayer = L.layerGroup().addTo(mapInstance);
  for (const s of data.stations) {
    const out = outages.has(s.stop_id);
    L.circleMarker([s.lat, s.lon], {
      radius: out ? 7 : 5, weight: out ? 4 : 2, color: out ? "#f2a33a" : "#121a2b", fillColor: "#fff", fillOpacity: 1,
    })
      .bindPopup(`<div class="popup"><h3>${esc(s.name)}</h3>${bullets(s.routes)}
        ${out ? `<p class="small">♿ ${esc(t("map.outageLegend"))}</p>` : ""}
        <p><a class="btn btn-small" href="#/station/${esc(s.stop_id)}">${esc(t("map.viewArrivals"))}</a></p></div>`)
      .addTo(stationLayer);
  }
  const bounds = L.latLngBounds(data.stations.map((s) => [s.lat, s.lon]));
  if (bounds.isValid()) mapInstance.fitBounds(bounds, { padding: [30, 30] });

  const toggles = main.querySelector("#line-toggles");
  toggles.innerHTML = data.lines.map((l) => `<button aria-pressed="true" data-route="${esc(l.route_id)}" aria-label="${esc(l.name)}">${bullet(l.route_id, l.color)}</button>`).join("");
  toggles.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-route]");
    if (!btn) return;
    const layer = layers.get(btn.dataset.route);
    const on = btn.getAttribute("aria-pressed") === "true";
    btn.setAttribute("aria-pressed", String(!on));
    if (layer) (on ? mapInstance.removeLayer(layer) : layer.addTo(mapInstance));
  });

  const issues = status.lines.filter((l) => l.severity >= 2);
  main.querySelector("#line-status").innerHTML = issues.map((l) =>
    `<div class="legend-row" style="margin-bottom:.4rem">${bullet(l.route_id, l.color, "sm")} ${statusPill(l.status, l.severity)}</div>`).join("");

  const nearby = main.querySelector("#nearby");
  main.querySelector("#near-me").addEventListener("click", () => {
    if (!navigator.geolocation) { nearby.textContent = t("map.noGeo"); return; }
    nearby.textContent = t("map.locating");
    navigator.geolocation.getCurrentPosition(async (pos) => {
      const { latitude, longitude } = pos.coords;
      L.circleMarker([latitude, longitude], { radius: 8, color: "#3a63b8", fillColor: "#3a63b8", fillOpacity: 0.6 }).addTo(mapInstance);
      mapInstance.setView([latitude, longitude], 15);
      try {
        const { stations } = await api.nearby(latitude, longitude);
        nearby.innerHTML = `<ul class="fav-list">${stations.map((s) => `<li class="fav-item">
          <a href="#/station/${esc(s.stop_id)}">${esc(s.name)}</a> ${bullets(s.routes)}
          <span class="next">${esc(t("map.away", { m: s.distance_m }))}</span></li>`).join("")}</ul>`;
      } catch (err) { nearby.innerHTML = errorBox(err); }
    }, () => { nearby.textContent = t("map.noGeo"); }, { enableHighAccuracy: true, timeout: 10000 });
  });
}
