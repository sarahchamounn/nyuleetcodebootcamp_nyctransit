// Small shared UI helpers: escaping, route bullets, toasts, station search box.
import { api } from "./api.js";
import { t } from "./i18n.js";

export function esc(value) {
  return String(value ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

export function html(strings, ...values) {
  return strings.reduce((out, s, i) => out + s + (i < values.length ? values[i] : ""), "");
}

// Official MTA colors (used when a route has no color in the database).
const FALLBACK_COLORS = {
  1: "EE352E", 2: "EE352E", 3: "EE352E", 4: "00933C", 5: "00933C", 6: "00933C", "6X": "00933C",
  7: "B933AD", "7X": "B933AD", A: "0039A6", C: "0039A6", E: "0039A6", B: "FF6319", D: "FF6319",
  F: "FF6319", FX: "FF6319", M: "FF6319", G: "6CBE45", J: "996633", Z: "996633", L: "A7A9AC",
  N: "FCCC0A", Q: "FCCC0A", R: "FCCC0A", W: "FCCC0A", S: "808183", GS: "808183", FS: "808183", H: "808183", SI: "0039A6",
};

export function routeColor(routeId, color) {
  const hex = (color || FALLBACK_COLORS[routeId] || "808183").replace("#", "");
  return `#${hex}`;
}

function textColorFor(hex) {
  const n = parseInt(hex.slice(1), 16);
  const [r, g, b] = [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  return (0.299 * r + 0.587 * g + 0.114 * b) > 170 ? "#111" : "#fff";
}

export function bullet(routeId, color, size = "") {
  const bg = routeColor(routeId, color);
  const label = String(routeId).replace(/X$/, "");
  return `<span class="bullet ${size}" style="background:${bg};color:${textColorFor(bg)}" aria-label="${esc(routeId)} line">${esc(label)}</span>`;
}

export function bullets(routes, size = "sm") {
  return `<span class="bullets">${(routes || []).map((r) => bullet(r.route_id || r, r.color, size)).join("")}</span>`;
}

export function statusPill(label, severity) {
  return `<span class="pill sev-${Math.min(severity ?? 1, 4)}">${esc(t(`sev.${label}`))}</span>`;
}

export function toast(title, body = "") {
  const box = document.getElementById("toasts");
  const el = document.createElement("div");
  el.className = "toast";
  el.innerHTML = `<b>${esc(title)}</b>${esc(body)}`;
  box.appendChild(el);
  setTimeout(() => el.remove(), 6000);
}

export function loading() { return `<p class="loading">${esc(t("common.loading"))}</p>`; }
export function errorBox(err) {
  console.error(err);
  return `<div class="error-box" role="alert">${esc(t("common.error"))}</div>`;
}

export function minutesLabel(minutes) {
  return minutes <= 0
    ? `<span class="mins now">${esc(t("common.now"))}</span>`
    : `<span class="mins">${minutes} <small>${esc(t("common.minAway"))}</small></span>`;
}

/**
 * Station autocomplete. Calls onPick({stop_id, name}) when the user chooses a result.
 * Returns an object with setValue(station) so callers can prefill it.
 */
export function stationPicker(input, onPick) {
  const list = document.createElement("ul");
  list.className = "suggestions";
  list.hidden = true;
  list.setAttribute("role", "listbox");
  input.parentElement.appendChild(list);
  input.setAttribute("autocomplete", "off");
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-expanded", "false");
  let timer = null;
  let seq = 0;

  const close = () => { list.hidden = true; input.setAttribute("aria-expanded", "false"); };

  input.addEventListener("input", () => {
    clearTimeout(timer);
    input.dataset.stopId = "";
    const query = input.value.trim();
    if (query.length < 2) { close(); return; }
    timer = setTimeout(async () => {
      const mine = ++seq;
      try {
        const { stations } = await api.stations(query);
        if (mine !== seq) return;
        list.innerHTML = stations.slice(0, 8).map((s) => `<li><button type="button" data-id="${esc(s.stop_id)}" data-name="${esc(s.name)}">
          <span>${esc(s.name)}</span> <span class="muted small">${esc(s.stop_id)}</span></button></li>`).join("")
          || `<li class="muted small" style="padding:.5rem">${esc(t("station.notFound"))}</li>`;
        list.hidden = false;
        input.setAttribute("aria-expanded", "true");
      } catch (err) { console.error(err); }
    }, 180);
  });
  list.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-id]");
    if (!btn) return;
    input.value = btn.dataset.name;
    input.dataset.stopId = btn.dataset.id;
    close();
    onPick({ stop_id: btn.dataset.id, name: btn.dataset.name });
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Escape") close();
    if (e.key === "ArrowDown" && !list.hidden) { e.preventDefault(); list.querySelector("button")?.focus(); }
    if (e.key === "Enter") {
      const first = list.querySelector("button[data-id]");
      if (first && !list.hidden) { e.preventDefault(); first.click(); }
    }
  });
  document.addEventListener("click", (e) => { if (!input.parentElement.contains(e.target)) close(); });
  return {
    setValue(station) { input.value = station.name; input.dataset.stopId = station.stop_id; },
  };
}
