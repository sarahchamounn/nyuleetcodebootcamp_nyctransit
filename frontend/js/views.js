// One render function per page. Each receives (main, params, ctx) where ctx.every(seconds, fn)
// registers a refresh that stops automatically when the user leaves the page.
import { api } from "./api.js";
import { currentUser, signIn } from "./auth.js";
import { formatClock, formatTime, t } from "./i18n.js";
import { bullet, bullets, errorBox, esc, loading, minutesLabel, routeColor, stationPicker, statusPill, toast } from "./ui.js";

const POPULAR = [
  { stop_id: "127", name: "Times Sq-42 St" }, { stop_id: "635", name: "14 St-Union Sq" },
  { stop_id: "631", name: "Grand Central-42 St" }, { stop_id: "A27", name: "42 St-Port Authority Bus Terminal" },
  { stop_id: "A28", name: "34 St-Penn Station" },
];

function setFreshness(iso) {
  const el = document.getElementById("freshness");
  if (el) el.textContent = iso ? t("common.updated", { time: formatClock(iso) }) : "";
}

const MAX_BADGES = 8;

// How serious an alert is, from its MTA type: 3 = suspended, 2 = delays, 1 = planned / notice.
function alertLevel(alert) {
  const type = (alert.type || "").toLowerCase();
  if (type.includes("suspend")) return type.startsWith("planned") ? 2 : 3;
  if (type.includes("delay")) return 2;
  return 1;
}

function sortAlerts(list) {
  return [...list].sort((a, b) => alertLevel(b) - alertLevel(a));
}

function alertItem(alert) {
  const routes = alert.routes || [];
  const extra = routes.length - MAX_BADGES;
  const level = alertLevel(alert);
  return `<li class="alert-item level-${level}">
    <div class="alert-top">
      <span class="alert-type">${esc(alert.type || "Alert")}</span>
      ${bullets(routes.slice(0, MAX_BADGES))}
      ${extra > 0 ? `<span class="more" title="${esc(routes.slice(MAX_BADGES).join(", "))}">${esc(t("alerts.more", { n: extra }))}</span>` : ""}
    </div>
    <p>${esc(alert.header)}</p>
  </li>`;
}

function alertList(list) {
  return `<ul class="alert-list">${sortAlerts(list).map(alertItem).join("")}</ul>`;
}

function alertGroup(title, list, open = false) {
  if (!list.length) return "";
  return `<details class="alert-group"${open ? " open" : ""}>
    <summary><h3>${esc(title)}</h3><span class="badge soft">${list.length}</span></summary>
    ${alertList(list)}
  </details>`;
}

// --------------------------------------------------------------------------
// Status dashboard
// --------------------------------------------------------------------------
export async function statusView(main, params, ctx) {
  let filter = params[0] || null;
  main.innerHTML = loading();

  async function draw() {
    try {
      const [status, alertsData, access] = await Promise.all([api.status(), api.alerts(), api.accessibility()]);
      const lines = status.lines;
      const issues = lines.filter((l) => l.severity >= 2).length;
      const all = alertsData.alerts;
      const subway = all.filter((a) => a.mode === "subway");
      const shown = filter ? subway.filter((a) => a.routes.includes(filter)) : subway;
      const now = shown.filter((a) => !(a.type || "").startsWith("Planned"));
      const planned = shown.filter((a) => (a.type || "").startsWith("Planned"));
      const bus = all.filter((a) => a.mode === "bus");
      const other = all.filter((a) => a.mode !== "subway" && a.mode !== "bus");
      main.innerHTML = `
        <div class="page-head">
          <div><h1>${esc(t("status.title"))}</h1><p class="muted">${esc(t("status.subtitle"))}</p></div>
        </div>
        <div class="summary-row">
          <div class="stat"><b>${lines.length - issues}</b><span>${esc(t("status.good"))}</span></div>
          <div class="stat"><b style="color:var(--bad)">${issues}</b><span>${esc(t("status.issues"))}</span></div>
          <div class="stat"><b>${subway.length}</b><span>${esc(t("status.alerts"))}</span></div>
          <div class="stat"><b>${access.outages.length}</b><span>${esc(t("status.outages"))}</span></div>
        </div>
        <div class="status-grid">
          ${lines.map((l) => `<button class="line-card" data-route="${esc(l.route_id)}" aria-pressed="${filter === l.route_id}">
              ${bullet(l.route_id, l.color, "lg")}
              <span>${statusPill(l.status, l.severity)}</span>
            </button>`).join("")}
        </div>
        <section style="margin-top:1.75rem">
          <div class="page-head" style="margin-bottom:.75rem">
            <h2>${esc(t("status.alertsTitle"))}</h2>
            ${filter ? `<button class="chip" id="clear-filter">${esc(t("status.all"))} ✕</button>` : ""}
          </div>
          ${filter ? `<p class="muted small">${esc(t("status.filtered", { route: filter }))}</p>` : ""}
          ${shown.length ? "" : `<p class="empty">${esc(t("status.noAlerts"))}</p>`}
          ${now.length ? alertList(now) : ""}
          ${planned.length ? `<h3 class="alert-sub">${esc(t("alerts.planned"))} <span class="badge soft">${planned.length}</span></h3>${alertList(planned)}` : ""}
          ${filter ? "" : `<div class="alert-groups">
            ${alertGroup(t("alerts.bus"), bus)}
            ${alertGroup(t("alerts.other"), other)}
          </div>`}
        </section>`;
      setFreshness(status.updated_at);
      main.querySelectorAll(".line-card").forEach((btn) => btn.addEventListener("click", () => {
        filter = filter === btn.dataset.route ? null : btn.dataset.route;
        draw();
      }));
      main.querySelector("#clear-filter")?.addEventListener("click", () => { filter = null; draw(); });
    } catch (err) { main.innerHTML = errorBox(err); }
  }
  await draw();
  ctx.every(30, draw);
}

// --------------------------------------------------------------------------
// Station search + arrivals
// --------------------------------------------------------------------------
export async function stationView(main, params, ctx) {
  const stopId = params[0];
  main.innerHTML = `
    <div class="page-head"><div><h1>${esc(t("station.title"))}</h1></div></div>
    <div class="field" style="max-width:520px;margin-bottom:1.25rem">
      <label for="station-q">${esc(t("station.search"))}</label>
      <input id="station-q" type="search" placeholder="${esc(t("station.placeholder"))}">
    </div>
    <div id="station-body"></div>`;
  stationPicker(main.querySelector("#station-q"), (s) => { location.hash = `#/station/${encodeURIComponent(s.stop_id)}`; });
  const body = main.querySelector("#station-body");

  if (!stopId) {
    body.innerHTML = `<h2>${esc(t("station.recent"))}</h2>
      <div class="chip-row">${POPULAR.map((s) => `<a class="chip" href="#/station/${s.stop_id}">${esc(s.name)}</a>`).join("")}</div>`;
    return;
  }

  body.innerHTML = loading();
  let favorite = null;

  async function draw() {
    try {
      const [arr, access] = await Promise.all([api.arrivals(stopId), api.accessibility({ stop: stopId, include_upcoming: "true" })]);
      if (!arr.station.name) { body.innerHTML = `<p class="empty">${esc(t("station.notFound"))}</p>`; return; }
      const routeIds = arr.station.routes.map((r) => r.route_id);
      const alertSets = await Promise.all(routeIds.map((r) => api.alerts({ route: r })));
      const seen = new Set();
      const alerts = alertSets.flatMap((d) => d.alerts).filter((a) => !seen.has(a.id) && seen.add(a.id));
      if (currentUser()) {
        try {
          const { favorites } = await api.favorites();
          favorite = favorites.find((f) => f.station && f.station.stop_id === stopId) || null;
        } catch { favorite = null; }
      }
      const list = (items) => items.length
        ? `<ul class="arrivals">${items.map((a) => `<li>${bullet(a.route_id)}<span>${esc(formatClock(a.arrival_time))}</span>${minutesLabel(a.minutes_away)}</li>`).join("")}</ul>`
        : `<p class="empty">${esc(t("station.noTrains"))}</p>`;
      const current = access.outages.filter((o) => !o.upcoming);
      body.innerHTML = `
        <div class="station-head">
          <h1>${esc(arr.station.name)}</h1>${bullets(arr.station.routes, "")}
          <button class="btn ${favorite ? "" : "btn-ghost"} fav-btn" id="fav">${esc(t(favorite ? "station.saved" : "station.save"))}</button>
        </div>
        <div class="grid grid-2">
          <section class="card"><h2>↑ ${esc(t("station.uptown"))}</h2>${list(arr.northbound)}</section>
          <section class="card"><h2>↓ ${esc(t("station.downtown"))}</h2>${list(arr.southbound)}</section>
          <section class="card"><h2>♿ ${esc(t("station.access"))}</h2>
            ${access.outages.length ? access.outages.map(outageRow).join("") : `<p class="empty">✓ ${esc(t("station.allWorking"))}</p>`}
          </section>
          <section class="card"><h2>⚠ ${esc(t("station.alerts"))}</h2>
            ${alerts.length ? alertList(alerts) : `<p class="empty">${esc(t("status.noAlerts"))}</p>`}
          </section>
        </div>`;
      if (current.length) body.querySelector(".station-head").insertAdjacentHTML("afterend",
        `<p class="warn-box" style="margin-bottom:1rem">♿ ${esc(t("trip.warnElevator", { name: arr.station.name }))}</p>`);
      setFreshness(arr.data_as_of);
      body.querySelector("#fav").addEventListener("click", async () => {
        if (!currentUser()) { toast(t("station.signInToSave")); try { await signIn(); } catch { /* not configured */ } return; }
        try {
          if (favorite) { await api.removeFavorite(favorite.id); toast(t("toast.removed")); }
          else { await api.addFavorite({ station: stopId }); toast(t("toast.saved"), arr.station.name); }
          draw();
        } catch (err) { toast(t("common.error")); console.error(err); }
      });
    } catch (err) { body.innerHTML = errorBox(err); }
  }
  await draw();
  ctx.every(30, draw);
}

function outageRow(o) {
  const kind = o.type === "Escalator" ? t("access.escalator") : t("access.elevator");
  const when = o.upcoming
    ? t("access.starts", { time: formatTime(o.outage_start) })
    : `${t("access.since", { time: formatTime(o.outage_start) })} · ${t("access.until", { time: formatTime(o.estimated_return) })}`;
  return `<div class="outage">
    <span class="icon" aria-hidden="true">${o.type === "Escalator" ? "⇅" : "♿"}</span>
    <div>
      <div><b>${esc(o.station_name)}</b> <span class="muted">· ${esc(kind)} ${esc(o.equipment)}</span>
        ${o.ada ? `<span class="badge">ADA</span>` : ""}${o.upcoming ? `<span class="badge soft">${esc(t("access.upcoming"))}</span>` : ""}</div>
      <div class="small">${esc(t("access.serving", { s: o.serving }))}</div>
      <div class="small muted">${esc(o.reason)} · ${esc(when)}</div>
    </div>
  </div>`;
}

// --------------------------------------------------------------------------
// Trip planner
// --------------------------------------------------------------------------
export async function tripView(main, params) {
  main.innerHTML = `
    <div class="page-head"><div><h1>${esc(t("trip.title"))}</h1><p class="muted">${esc(t("trip.subtitle"))}</p></div></div>
    <form class="card trip-form" id="trip-form">
      <div class="field"><label for="trip-from">${esc(t("trip.from"))}</label><input id="trip-from" type="search" placeholder="${esc(t("station.placeholder"))}"></div>
      <button type="button" class="btn btn-ghost swap" id="swap" aria-label="${esc(t("trip.swap"))}">⇄</button>
      <div class="field"><label for="trip-to">${esc(t("trip.to"))}</label><input id="trip-to" type="search" placeholder="${esc(t("station.placeholder"))}"></div>
      <button class="btn swap" type="submit">${esc(t("trip.go"))}</button>
    </form>
    <div id="trip-results" style="margin-top:1.25rem"></div>`;
  const fromInput = main.querySelector("#trip-from");
  const toInput = main.querySelector("#trip-to");
  const from = stationPicker(fromInput, () => {});
  const to = stationPicker(toInput, () => {});
  const results = main.querySelector("#trip-results");

  main.querySelector("#swap").addEventListener("click", () => {
    const a = { name: fromInput.value, stop_id: fromInput.dataset.stopId || "" };
    const b = { name: toInput.value, stop_id: toInput.dataset.stopId || "" };
    from.setValue(b); to.setValue(a);
  });

  async function search(fromId, toId) {
    if (!fromId || !toId) { results.innerHTML = `<p class="warn-box">${esc(t("trip.pick"))}</p>`; return; }
    history.replaceState(null, "", `#/trip/${encodeURIComponent(fromId)}/${encodeURIComponent(toId)}`);
    results.innerHTML = loading();
    try {
      const [plan, status, access] = await Promise.all([api.route(fromId, toId), api.status(), api.accessibility()]);
      if (!fromInput.value) from.setValue({ stop_id: fromId, name: plan.from });
      if (!toInput.value) to.setValue({ stop_id: toId, name: plan.to });
      if (!plan.options.length) { results.innerHTML = `<p class="empty">${esc(t("trip.none"))}</p>`; return; }
      const troubled = new Map(status.lines.filter((l) => l.severity >= 2).map((l) => [l.route_id, l]));
      const outageStations = new Set(access.outages.map((o) => o.stop_id));
      const now = Date.now();
      results.innerHTML = `<div class="grid">${plan.options.map((opt) => {
        const stops = opt.legs.reduce((n, l) => n + l.stops, 0);
        const next = opt.next_departure ? Math.max(0, Math.floor((new Date(opt.next_departure) - now) / 60000)) : null;
        const warnings = [
          ...opt.legs.filter((l) => troubled.has(l.route_id)).map((l) => `⚠ ${t("trip.warnAlert", { route: l.route_id })}`),
          ...[opt.legs[0].from_station, opt.legs.at(-1).to_station, ...opt.legs.slice(1).map((l) => l.from_station)]
            .filter((s) => outageStations.has(s))
            .map((s) => `♿ ${t("trip.warnElevator", { name: opt.legs.flatMap((l) => [[l.from_station, l.from_name], [l.to_station, l.to_name]]).find(([id]) => id === s)?.[1] || s })}`),
        ];
        return `<article class="card option">
          <div class="option-head">
            <div class="bullets">${opt.legs.map((l) => bullet(l.route_id)).join('<span class="muted">→</span>')}</div>
            <div class="muted small">${esc(opt.transfers ? t("trip.transfers") : t("trip.direct"))} · ${esc(t("trip.stops", { n: stops }))}</div>
            <b>${next === null ? esc(t("trip.noNext")) : esc(t("trip.next", { m: next }))}</b>
          </div>
          <ol class="legs">${opt.legs.map((l, i) => `
            ${i > 0 ? `<li class="transfer-note">↳ ${esc(t("trip.transfer", { name: opt.legs[i - 1].to_name }))}</li>` : ""}
            <li class="leg"><span class="rail">${bullet(l.route_id, null, "lg")}</span>
              <div><b>${esc(l.from_name)}</b> → <b>${esc(l.to_name)}</b>
              <div class="muted small">${esc(l.direction === "N" ? t("station.uptown") : t("station.downtown"))} · ${esc(t("trip.stops", { n: l.stops }))}</div></div>
            </li>`).join("")}</ol>
          ${[...new Set(warnings)].map((w) => `<p class="warn-box">${esc(w)}</p>`).join("")}
        </article>`;
      }).join("")}</div>`;
    } catch (err) { results.innerHTML = errorBox(err); }
  }

  main.querySelector("#trip-form").addEventListener("submit", (e) => {
    e.preventDefault();
    search(fromInput.dataset.stopId, toInput.dataset.stopId);
  });
  if (params[0] && params[1]) await search(params[0], params[1]);
}

// --------------------------------------------------------------------------
// Accessibility
// --------------------------------------------------------------------------
export async function accessView(main, params, ctx) {
  let upcoming = false;
  let adaOnly = false;
  main.innerHTML = `
    <div class="page-head"><div><h1>${esc(t("access.title"))}</h1><p class="muted">${esc(t("access.subtitle"))}</p></div>
      <div class="chip-row">
        <button class="chip" id="f-current" aria-pressed="true">${esc(t("access.current"))}</button>
        <button class="chip" id="f-upcoming" aria-pressed="false">${esc(t("access.upcoming"))}</button>
        <button class="chip" id="f-ada" aria-pressed="false">${esc(t("access.adaOnly"))}</button>
      </div></div>
    <section class="card" id="access-list">${loading()}</section>`;
  const box = main.querySelector("#access-list");
  async function draw() {
    try {
      const { outages } = await api.accessibility({ include_upcoming: "true", ada_only: adaOnly ? "true" : "" });
      const shown = outages.filter((o) => o.upcoming === upcoming);
      box.innerHTML = shown.length
        ? shown.map((o) => o.stop_id ? outageRow(o).replace("<b>", `<b><a href="#/station/${esc(o.stop_id)}">`).replace("</b>", "</a></b>") : outageRow(o)).join("")
        : `<p class="empty">${esc(t("access.none"))}</p>`;
    } catch (err) { box.innerHTML = errorBox(err); }
  }
  const cur = main.querySelector("#f-current"), up = main.querySelector("#f-upcoming"), ada = main.querySelector("#f-ada");
  cur.addEventListener("click", () => { upcoming = false; cur.setAttribute("aria-pressed", "true"); up.setAttribute("aria-pressed", "false"); draw(); });
  up.addEventListener("click", () => { upcoming = true; up.setAttribute("aria-pressed", "true"); cur.setAttribute("aria-pressed", "false"); draw(); });
  ada.addEventListener("click", () => { adaOnly = !adaOnly; ada.setAttribute("aria-pressed", String(adaOnly)); draw(); });
  await draw();
  ctx.every(60, draw);
}

// --------------------------------------------------------------------------
// Bus arrivals (MTA Bus Time)
// --------------------------------------------------------------------------
export async function busView(main, params, ctx) {
  const enabled = (window.APP_CONFIG || {}).busEnabled;
  main.innerHTML = `
    <div class="page-head"><div><h1>${esc(t("bus.title"))}</h1><p class="muted">${esc(t("bus.subtitle"))}</p></div></div>
    ${enabled ? "" : `<p class="warn-box">${esc(t("bus.disabled"))}</p>`}
    <form class="card" id="bus-form" style="display:flex;gap:.75rem;align-items:end;max-width:520px;margin-top:1rem">
      <div class="field" style="flex:1"><label for="bus-stop">${esc(t("bus.code"))}</label>
        <input id="bus-stop" inputmode="numeric" pattern="[0-9]+" value="${esc(params[0] || "")}"></div>
      <button class="btn" type="submit">${esc(t("bus.go"))}</button>
    </form>
    <div id="bus-results" style="margin-top:1rem"></div>`;
  const results = main.querySelector("#bus-results");
  async function draw(stop) {
    if (!stop) return;
    results.innerHTML = loading();
    try {
      const data = await api.busArrivals(stop);
      results.innerHTML = data.routes.length
        ? `<div class="grid grid-2">${data.routes.map((r) => `<section class="card"><h2>${bullet(r.route_id, "1D4ED8")} ${esc(r.route_id)}</h2>
            <ul class="arrivals">${r.arrivals.map((a) => `<li><span>${esc(formatClock(a.arrival_time))}</span>${minutesLabel(a.minutes_away)}</li>`).join("")}</ul></section>`).join("")}</div>`
        : `<p class="empty">${esc(t("bus.none"))}</p>`;
      setFreshness(data.data_as_of);
    } catch (err) { results.innerHTML = errorBox(err); }
  }
  main.querySelector("#bus-form").addEventListener("submit", (e) => {
    e.preventDefault();
    const stop = main.querySelector("#bus-stop").value.trim();
    history.replaceState(null, "", `#/bus/${encodeURIComponent(stop)}`);
    draw(stop);
  });
  await draw(params[0]);
  ctx.every(30, () => draw(main.querySelector("#bus-stop").value.trim()));
}

// --------------------------------------------------------------------------
// My trips: favorites, personal alerts, notifications
// --------------------------------------------------------------------------
export async function meView(main, params, ctx) {
  const user = currentUser();
  main.innerHTML = `<div class="page-head"><div><h1>${esc(t("me.title"))}</h1><p class="muted">${esc(t("me.subtitle"))}</p></div></div><div id="me-body">${loading()}</div>`;
  const body = main.querySelector("#me-body");
  if (!user) {
    body.innerHTML = `<section class="card"><p>${esc(t("me.signedOut"))}</p><button class="btn" id="me-signin">${esc(t("auth.signIn"))}</button></section>`;
    body.querySelector("#me-signin").addEventListener("click", () => signIn().catch(() => toast(t("auth.unavailable"))));
    return;
  }

  async function draw() {
    try {
      const [{ favorites }, { alerts }, { routes }] = await Promise.all([api.favorites(), api.myAlerts(), api.routes()]);
      const stationFavs = favorites.filter((f) => f.kind === "station");
      const nextTrains = await Promise.all(stationFavs.map((f) => api.arrivals(f.station.stop_id).catch(() => null)));
      const nextFor = new Map(stationFavs.map((f, i) => {
        const d = nextTrains[i];
        const all = d ? [...d.northbound, ...d.southbound].sort((a, b) => a.minutes_away - b.minutes_away) : [];
        return [f.id, all[0]];
      }));
      const savedRoutes = new Set(favorites.filter((f) => f.kind === "route").map((f) => f.route_id));
      const perm = "Notification" in window ? Notification.permission : "denied";
      body.innerHTML = `
        <p class="muted">${esc(t("me.signedInAs", { name: user.name }))}</p>
        <div class="grid grid-2">
          <section class="card"><h2>★ ${esc(t("me.favorites"))}</h2>
            ${favorites.length ? `<ul class="fav-list">${favorites.map((f) => {
              const nxt = nextFor.get(f.id);
              return f.kind === "station"
                ? `<li class="fav-item">🚉 <a href="#/station/${esc(f.station.stop_id)}">${esc(f.station.name)}</a>
                    <span class="next">${nxt ? `${bullet(nxt.route_id, null, "sm")} ${nxt.minutes_away > 0 ? `${nxt.minutes_away} ${esc(t("common.minAway"))}` : esc(t("common.now"))}` : ""}</span>
                    <button class="icon-btn" data-remove="${f.id}" aria-label="Remove">✕</button></li>`
                : `<li class="fav-item">${bullet(f.route_id)} <a href="#/status/${esc(f.route_id)}">${esc(routes.find((r) => r.route_id === f.route_id)?.long_name || f.route_id)}</a>
                    <span class="next"></span><button class="icon-btn" data-remove="${f.id}" aria-label="Remove">✕</button></li>`;
            }).join("")}</ul>` : `<p class="empty">${esc(t("me.noFavorites"))}</p>`}
            <h3 style="margin-top:1rem;font-size:.95rem">${esc(t("me.addLine"))}</h3>
            <div class="line-toggles">${routes.filter((r) => r.mode === "subway").map((r) =>
              `<button data-route="${esc(r.route_id)}" aria-pressed="${savedRoutes.has(r.route_id)}" aria-label="${esc(r.route_id)}">${bullet(r.route_id, r.color)}</button>`).join("")}</div>
          </section>
          <section class="card"><h2>🔔 ${esc(t("me.alerts"))}</h2>
            ${alerts.length ? alertList(alerts) : `<p class="empty">${esc(t("me.noAlerts"))}</p>`}
            <div class="toggle-row" style="margin-top:1rem;border-top:1px solid var(--line);padding-top:1rem">
              <span>${esc(t("me.notify"))}</span>
              ${perm === "granted" ? `<span class="pill sev-0">${esc(t("me.notifyOn"))}</span>`
                : perm === "denied" ? `<span class="muted small">${esc(t("me.notifyBlocked"))}</span>`
                : `<button class="btn btn-small" id="notify">${esc(t("me.notifyOff"))}</button>`}
            </div>
          </section>
        </div>`;
      body.querySelectorAll("[data-remove]").forEach((b) => b.addEventListener("click", async () => {
        await api.removeFavorite(b.dataset.remove); toast(t("toast.removed")); draw();
      }));
      body.querySelectorAll(".line-toggles [data-route]").forEach((b) => b.addEventListener("click", async () => {
        const fav = favorites.find((f) => f.route_id === b.dataset.route);
        if (fav) await api.removeFavorite(fav.id); else await api.addFavorite({ route: b.dataset.route });
        toast(t(fav ? "toast.removed" : "toast.saved"), b.dataset.route);
        draw();
      }));
      body.querySelector("#notify")?.addEventListener("click", async () => { await Notification.requestPermission(); draw(); });
    } catch (err) { body.innerHTML = errorBox(err); }
  }
  await draw();
  ctx.every(60, draw);
}
