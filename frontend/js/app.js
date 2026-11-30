// App shell: hash router, language switch, sign-in button, and delay-alert notifications.
import { api } from "./api.js";
import { authMode, currentUser, initAuth, onAuthChange, signIn, signOut } from "./auth.js";
import { applyStatic, getLang, setLang, t } from "./i18n.js";
import { mapView } from "./map.js";
import { toast } from "./ui.js";
import { accessView, busView, meView, stationView, statusView, tripView } from "./views.js";

const ROUTES = {
  status: statusView, map: mapView, station: stationView, trip: tripView,
  access: accessView, bus: busView, me: meView,
};

const main = document.getElementById("main");
let cleanup = [];

function parseHash() {
  const parts = location.hash.replace(/^#\/?/, "").split("/").filter(Boolean).map(decodeURIComponent);
  const name = ROUTES[parts[0]] ? parts[0] : "status";
  return { name, params: parts.slice(1) };
}

async function render() {
  cleanup.forEach((fn) => fn());
  cleanup = [];
  const { name, params } = parseHash();
  document.querySelectorAll(".tabs a").forEach((a) => {
    const active = a.dataset.tab === name;
    a.classList.toggle("active", active);
    if (active) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
  });
  document.getElementById("freshness").textContent = "";
  const ctx = {
    every(seconds, fn) {
      const id = setInterval(() => { if (!document.hidden) fn(); }, seconds * 1000);
      cleanup.push(() => clearInterval(id));
    },
    onLeave(fn) { cleanup.push(fn); },
  };
  main.classList.remove("full");
  await ROUTES[name](main, params, ctx);
}

// --- Language ---------------------------------------------------------------
const langSelect = document.getElementById("lang-select");
langSelect.value = getLang();
setLang(getLang());
langSelect.addEventListener("change", async () => {
  setLang(langSelect.value);
  updateAuthButton(currentUser());
  if (currentUser()) api.updateMe({ preferred_language: langSelect.value }).catch(() => {});
  render();
});

// --- Sign-in button -----------------------------------------------------------
const authButton = document.getElementById("auth-button");
function updateAuthButton(user) {
  authButton.textContent = user ? t("auth.signOut") : t("auth.signIn");
  authButton.classList.toggle("btn-ghost", Boolean(user));
  authButton.hidden = authMode() === "none";
}
authButton.addEventListener("click", async () => {
  try {
    if (currentUser()) await signOut(); else await signIn();
  } catch (err) { console.error(err); toast(t("auth.unavailable")); }
});

// --- Delay alerts for saved lines and stations --------------------------------
const bell = document.getElementById("bell");
const bellCount = document.getElementById("bell-count");
let alertTimer = null;

function seenAlerts() {
  try { return new Set(JSON.parse(localStorage.getItem("seenAlerts") || "[]")); } catch { return new Set(); }
}

async function checkMyAlerts() {
  if (!currentUser()) return;
  try {
    const { alerts } = await api.myAlerts();
    const seen = seenAlerts();
    const fresh = alerts.filter((a) => !seen.has(a.id));
    bell.hidden = alerts.length === 0;
    bellCount.textContent = String(alerts.length);
    for (const alert of fresh) {
      const title = `${t("toast.newAlert")}: ${alert.routes.join(", ")}`;
      toast(title, alert.header);
      if ("Notification" in window && Notification.permission === "granted") {
        try {
          new Notification(title, { body: alert.header, icon: "/static/img/icon.svg", tag: alert.id });
        } catch { /* some mobile browsers only allow notifications from a service worker */ }
      }
    }
    try { localStorage.setItem("seenAlerts", JSON.stringify(alerts.map((a) => a.id))); } catch { /* ignore */ }
  } catch (err) { console.warn("alert check failed", err); }
}

onAuthChange((user) => {
  updateAuthButton(user);
  clearInterval(alertTimer);
  bell.hidden = true;
  if (user) {
    api.me().then((profile) => {
      if (profile.preferred_language && profile.preferred_language !== getLang() && !localStorage.getItem("lang")) {
        setLang(profile.preferred_language); langSelect.value = profile.preferred_language;
      }
    }).catch(() => {});
    checkMyAlerts();
    alertTimer = setInterval(checkMyAlerts, 60_000);
  }
});

window.addEventListener("hashchange", () => { render(); main.focus({ preventScroll: true }); });

applyStatic();
initAuth()
  .catch((err) => console.error("auth init failed", err))
  .finally(() => {
    render();
    // From now on, re-render when sign-in state changes so pages like "My trips" update.
    let first = true;
    onAuthChange(() => { if (first) { first = false; return; } render(); });
  });
