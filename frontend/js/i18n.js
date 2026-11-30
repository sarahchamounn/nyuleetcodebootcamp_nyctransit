// UI text in every supported language. Alert text itself comes translated from the MTA
// (the API picks the language with ?lang=), so only the interface lives here.
const STRINGS = {
  en: {
    "nav.status": "Status", "nav.map": "Map", "nav.station": "Stations", "nav.trip": "Trip planner",
    "nav.access": "Accessibility", "nav.bus": "Bus", "nav.me": "My trips",
    "lang.label": "Language",
    "footer.data": "Data: MTA open data feeds. Not an official MTA app.",
    "common.cancel": "Cancel", "common.loading": "Loading…", "common.error": "Something went wrong. Try again in a moment.",
    "common.updated": "Updated {time}", "common.minAway": "min", "common.now": "Now",
    "auth.signIn": "Sign in", "auth.signOut": "Sign out", "auth.name": "Name",
    "auth.devTitle": "Sign in (development)",
    "auth.devHelp": "Firebase isn't configured on this server, so you can sign in with any name for testing.",
    "auth.unavailable": "Sign-in isn't set up on this server.",
    "status.title": "Service status", "status.subtitle": "Every subway line, refreshed every 30 seconds.",
    "status.good": "lines with good service", "status.issues": "lines with issues", "status.alerts": "subway alerts",
    "status.outages": "elevators/escalators out",
    "status.alertsTitle": "Subway alerts", "alerts.planned": "Planned work", "alerts.bus": "Bus alerts", "alerts.other": "Rail & other alerts", "alerts.more": "+{n} more", "status.noAlerts": "No active alerts right now.",
    "status.all": "All lines", "status.filtered": "Showing alerts for the {route} line",
    "sev.Good service": "Good service", "sev.Delays": "Delays", "sev.Suspended": "Suspended",
    "sev.Service change": "Service change", "sev.Planned work": "Planned work", "sev.Advisory": "Advisory",
    "sev.No scheduled service": "No scheduled service",
    "map.title": "Subway map", "map.help": "Tap a station to see arrivals. Tap a line to show or hide it.",
    "map.nearMe": "Stations near me", "map.locating": "Finding your location…",
    "map.noGeo": "Location isn't available. Check your browser permissions.",
    "map.outageLegend": "Elevator or escalator out of service", "map.stationLegend": "Station",
    "map.viewArrivals": "View arrivals", "map.away": "{m} m away",
    "station.title": "Stations", "station.search": "Search for a station", "station.placeholder": "e.g. Times Sq, Union Sq, 125 St",
    "station.uptown": "Uptown / Northbound", "station.downtown": "Downtown / Southbound",
    "station.noTrains": "No trains predicted right now.", "station.access": "Accessibility",
    "station.allWorking": "All elevators and escalators reported working.",
    "station.alerts": "Alerts on these lines", "station.save": "☆ Save", "station.saved": "★ Saved",
    "station.signInToSave": "Sign in to save stations.", "station.notFound": "Station not found.",
    "station.recent": "Popular stations",
    "trip.title": "Trip planner", "trip.subtitle": "Direct and one-transfer subway trips, with the next train.",
    "trip.from": "From", "trip.to": "To", "trip.go": "Find trips", "trip.swap": "Swap",
    "trip.none": "No subway trip found with at most one transfer.", "trip.stops": "{n} stops",
    "trip.transfer": "Transfer at {name}", "trip.direct": "Direct", "trip.transfers": "1 transfer",
    "trip.next": "Next train in {m} min", "trip.noNext": "No live departure yet",
    "trip.warnAlert": "Heads up: the {route} line has an active alert.",
    "trip.warnElevator": "Elevator or escalator out at {name}.",
    "trip.pick": "Choose both stations from the list.",
    "access.title": "Accessibility", "access.subtitle": "Elevators and escalators out of service across the system.",
    "access.current": "Out now", "access.upcoming": "Planned", "access.adaOnly": "ADA elevators only",
    "access.none": "No outages match these filters.", "access.until": "Expected back {time}",
    "access.since": "Out since {time}", "access.starts": "Starts {time}", "access.serving": "Serves: {s}",
    "access.elevator": "Elevator", "access.escalator": "Escalator",
    "bus.title": "Bus arrivals", "bus.subtitle": "Enter the stop code from the bus stop sign (e.g. 401921).",
    "bus.code": "Bus stop code", "bus.go": "Show buses", "bus.none": "No buses predicted at this stop right now.",
    "bus.disabled": "Bus arrivals need an MTA Bus Time key on the server (MTA_BUS_TIME_KEY).",
    "me.title": "My trips", "me.subtitle": "Your saved stations and lines, and alerts that affect them.",
    "me.signedOut": "Sign in to save stations and lines and get delay alerts.",
    "me.favorites": "Saved stations and lines", "me.noFavorites": "Nothing saved yet. Open a station and tap ☆ Save.",
    "me.addLine": "Save a line", "me.alerts": "Alerts for you", "me.noAlerts": "No alerts on your saved lines and stations.",
    "me.notify": "Browser notifications for new alerts", "me.notifyOn": "On", "me.notifyOff": "Turn on",
    "me.notifyBlocked": "Notifications are blocked in your browser settings.",
    "me.signedInAs": "Signed in as {name}", "me.language": "Preferred language",
    "toast.newAlert": "New alert on your lines", "toast.saved": "Saved", "toast.removed": "Removed",
  },
  es: {
    "nav.status": "Estado", "nav.map": "Mapa", "nav.station": "Estaciones", "nav.trip": "Planificar viaje",
    "nav.access": "Accesibilidad", "nav.bus": "Autobús", "nav.me": "Mis viajes",
    "lang.label": "Idioma",
    "footer.data": "Datos: feeds abiertos de la MTA. No es una app oficial de la MTA.",
    "common.cancel": "Cancelar", "common.loading": "Cargando…", "common.error": "Algo salió mal. Inténtelo de nuevo en un momento.",
    "common.updated": "Actualizado {time}", "common.minAway": "min", "common.now": "Ahora",
    "auth.signIn": "Iniciar sesión", "auth.signOut": "Cerrar sesión", "auth.name": "Nombre",
    "auth.devTitle": "Iniciar sesión (desarrollo)",
    "auth.devHelp": "Firebase no está configurado en este servidor; puede entrar con cualquier nombre para probar.",
    "auth.unavailable": "El inicio de sesión no está configurado en este servidor.",
    "status.title": "Estado del servicio", "status.subtitle": "Todas las líneas del metro, actualizadas cada 30 segundos.",
    "status.good": "líneas con buen servicio", "status.issues": "líneas con problemas", "status.alerts": "alertas del metro",
    "status.outages": "ascensores/escaleras fuera de servicio",
    "status.alertsTitle": "Alertas del metro", "alerts.planned": "Obras programadas", "alerts.bus": "Alertas de autobús", "alerts.other": "Alertas de tren y otras", "alerts.more": "+{n} más", "status.noAlerts": "No hay alertas activas ahora.",
    "status.all": "Todas las líneas", "status.filtered": "Alertas de la línea {route}",
    "sev.Good service": "Buen servicio", "sev.Delays": "Retrasos", "sev.Suspended": "Suspendido",
    "sev.Service change": "Cambio de servicio", "sev.Planned work": "Obras programadas", "sev.Advisory": "Aviso",
    "sev.No scheduled service": "Sin servicio programado",
    "map.title": "Mapa del metro", "map.help": "Toque una estación para ver las llegadas. Toque una línea para mostrarla u ocultarla.",
    "map.nearMe": "Estaciones cerca de mí", "map.locating": "Buscando su ubicación…",
    "map.noGeo": "La ubicación no está disponible. Revise los permisos del navegador.",
    "map.outageLegend": "Ascensor o escalera fuera de servicio", "map.stationLegend": "Estación",
    "map.viewArrivals": "Ver llegadas", "map.away": "a {m} m",
    "station.title": "Estaciones", "station.search": "Buscar una estación", "station.placeholder": "p. ej. Times Sq, Union Sq, 125 St",
    "station.uptown": "Hacia el norte (Uptown)", "station.downtown": "Hacia el sur (Downtown)",
    "station.noTrains": "No hay trenes previstos ahora.", "station.access": "Accesibilidad",
    "station.allWorking": "Todos los ascensores y escaleras funcionan.",
    "station.alerts": "Alertas en estas líneas", "station.save": "☆ Guardar", "station.saved": "★ Guardada",
    "station.signInToSave": "Inicie sesión para guardar estaciones.", "station.notFound": "Estación no encontrada.",
    "station.recent": "Estaciones populares",
    "trip.title": "Planificar viaje", "trip.subtitle": "Viajes directos o con un trasbordo, con el próximo tren.",
    "trip.from": "Desde", "trip.to": "Hasta", "trip.go": "Buscar viajes", "trip.swap": "Invertir",
    "trip.none": "No se encontró un viaje con como máximo un trasbordo.", "trip.stops": "{n} paradas",
    "trip.transfer": "Trasbordo en {name}", "trip.direct": "Directo", "trip.transfers": "1 trasbordo",
    "trip.next": "Próximo tren en {m} min", "trip.noNext": "Sin salida en vivo todavía",
    "trip.warnAlert": "Atención: la línea {route} tiene una alerta activa.",
    "trip.warnElevator": "Ascensor o escalera fuera de servicio en {name}.",
    "trip.pick": "Elija ambas estaciones de la lista.",
    "access.title": "Accesibilidad", "access.subtitle": "Ascensores y escaleras mecánicas fuera de servicio en todo el sistema.",
    "access.current": "Fuera ahora", "access.upcoming": "Programadas", "access.adaOnly": "Solo ascensores ADA",
    "access.none": "Ninguna interrupción coincide con estos filtros.", "access.until": "Regreso previsto {time}",
    "access.since": "Fuera desde {time}", "access.starts": "Empieza {time}", "access.serving": "Da acceso a: {s}",
    "access.elevator": "Ascensor", "access.escalator": "Escalera mecánica",
    "bus.title": "Llegadas de autobuses", "bus.subtitle": "Escriba el código de la parada (p. ej. 401921).",
    "bus.code": "Código de parada", "bus.go": "Ver autobuses", "bus.none": "No hay autobuses previstos en esta parada ahora.",
    "bus.disabled": "Las llegadas de autobuses necesitan una clave MTA Bus Time en el servidor.",
    "me.title": "Mis viajes", "me.subtitle": "Sus estaciones y líneas guardadas, y las alertas que les afectan.",
    "me.signedOut": "Inicie sesión para guardar estaciones y líneas y recibir alertas de retrasos.",
    "me.favorites": "Estaciones y líneas guardadas", "me.noFavorites": "Aún no hay nada guardado. Abra una estación y toque ☆ Guardar.",
    "me.addLine": "Guardar una línea", "me.alerts": "Alertas para usted", "me.noAlerts": "No hay alertas en sus líneas y estaciones.",
    "me.notify": "Notificaciones del navegador para nuevas alertas", "me.notifyOn": "Activadas", "me.notifyOff": "Activar",
    "me.notifyBlocked": "Las notificaciones están bloqueadas en su navegador.",
    "me.signedInAs": "Sesión iniciada como {name}", "me.language": "Idioma preferido",
    "toast.newAlert": "Nueva alerta en sus líneas", "toast.saved": "Guardado", "toast.removed": "Eliminado",
  },
  zh: {
    "nav.status": "运行状态", "nav.map": "地图", "nav.station": "车站", "nav.trip": "行程规划",
    "nav.access": "无障碍", "nav.bus": "巴士", "nav.me": "我的行程",
    "lang.label": "语言",
    "footer.data": "数据来源：MTA 开放数据。本应用非 MTA 官方应用。",
    "common.cancel": "取消", "common.loading": "加载中…", "common.error": "出错了，请稍后再试。",
    "common.updated": "更新于 {time}", "common.minAway": "分钟", "common.now": "即将到达",
    "auth.signIn": "登录", "auth.signOut": "退出", "auth.name": "名字",
    "auth.devTitle": "登录（开发模式）",
    "auth.devHelp": "此服务器未配置 Firebase，可使用任意名字登录进行测试。",
    "auth.unavailable": "此服务器未设置登录功能。",
    "status.title": "运行状态", "status.subtitle": "所有地铁线路，每 30 秒更新。",
    "status.good": "条线路运行正常", "status.issues": "条线路有问题", "status.alerts": "条地铁通知",
    "status.outages": "部电梯/扶梯停用",
    "status.alertsTitle": "地铁通知", "alerts.planned": "计划施工", "alerts.bus": "公交通知", "alerts.other": "铁路及其他通知", "alerts.more": "另有 {n} 条", "status.noAlerts": "目前没有有效通知。",
    "status.all": "所有线路", "status.filtered": "{route} 线的通知",
    "sev.Good service": "运行正常", "sev.Delays": "延误", "sev.Suspended": "停运",
    "sev.Service change": "服务变更", "sev.Planned work": "计划施工", "sev.Advisory": "提示",
    "sev.No scheduled service": "无计划服务",
    "map.title": "地铁地图", "map.help": "点击车站查看到站时间。点击线路可显示或隐藏。",
    "map.nearMe": "我附近的车站", "map.locating": "正在定位…",
    "map.noGeo": "无法获取位置，请检查浏览器权限。",
    "map.outageLegend": "电梯或扶梯停用", "map.stationLegend": "车站",
    "map.viewArrivals": "查看到站时间", "map.away": "距离 {m} 米",
    "station.title": "车站", "station.search": "搜索车站", "station.placeholder": "例如 Times Sq、Union Sq、125 St",
    "station.uptown": "北行 / 上城", "station.downtown": "南行 / 下城",
    "station.noTrains": "目前没有列车预报。", "station.access": "无障碍设施",
    "station.allWorking": "所有电梯和扶梯运行正常。",
    "station.alerts": "这些线路的通知", "station.save": "☆ 收藏", "station.saved": "★ 已收藏",
    "station.signInToSave": "登录后可收藏车站。", "station.notFound": "未找到车站。",
    "station.recent": "热门车站",
    "trip.title": "行程规划", "trip.subtitle": "直达或一次换乘的地铁行程，并显示下一班车。",
    "trip.from": "出发", "trip.to": "到达", "trip.go": "查找行程", "trip.swap": "交换",
    "trip.none": "未找到最多换乘一次的地铁行程。", "trip.stops": "{n} 站",
    "trip.transfer": "在 {name} 换乘", "trip.direct": "直达", "trip.transfers": "换乘 1 次",
    "trip.next": "下一班车 {m} 分钟后", "trip.noNext": "暂无实时发车信息",
    "trip.warnAlert": "注意：{route} 线有有效通知。",
    "trip.warnElevator": "{name} 的电梯或扶梯停用。",
    "trip.pick": "请从列表中选择两个车站。",
    "access.title": "无障碍", "access.subtitle": "全系统停用的电梯和扶梯。",
    "access.current": "当前停用", "access.upcoming": "计划停用", "access.adaOnly": "仅 ADA 电梯",
    "access.none": "没有符合条件的停用信息。", "access.until": "预计 {time} 恢复",
    "access.since": "自 {time} 停用", "access.starts": "{time} 开始", "access.serving": "服务：{s}",
    "access.elevator": "电梯", "access.escalator": "扶梯",
    "bus.title": "巴士到站", "bus.subtitle": "输入巴士站牌上的站点代码（例如 401921）。",
    "bus.code": "巴士站代码", "bus.go": "查看巴士", "bus.none": "该站目前没有巴士预报。",
    "bus.disabled": "巴士到站功能需要在服务器上配置 MTA Bus Time 密钥。",
    "me.title": "我的行程", "me.subtitle": "已收藏的车站和线路，以及相关通知。",
    "me.signedOut": "登录后可收藏车站和线路并接收延误提醒。",
    "me.favorites": "已收藏的车站和线路", "me.noFavorites": "还没有收藏。打开车站并点击 ☆ 收藏。",
    "me.addLine": "收藏线路", "me.alerts": "与你相关的通知", "me.noAlerts": "你收藏的线路和车站没有通知。",
    "me.notify": "新通知时发送浏览器提醒", "me.notifyOn": "已开启", "me.notifyOff": "开启",
    "me.notifyBlocked": "浏览器已阻止通知。",
    "me.signedInAs": "已登录：{name}", "me.language": "首选语言",
    "toast.newAlert": "你的线路有新通知", "toast.saved": "已收藏", "toast.removed": "已移除",
  },
};

export const LANGUAGES = Object.keys(STRINGS);

function initialLang() {
  try {
    const saved = localStorage.getItem("lang");
    if (saved && STRINGS[saved]) return saved;
  } catch { /* storage unavailable */ }
  const browser = (navigator.language || "en").slice(0, 2);
  return STRINGS[browser] ? browser : "en";
}

let current = initialLang();

export function getLang() { return current; }

export function setLang(lang) {
  if (!STRINGS[lang]) return;
  current = lang;
  try { localStorage.setItem("lang", lang); } catch { /* ignore */ }
  document.documentElement.lang = lang === "zh" ? "zh-CN" : lang;
  applyStatic();
}

export function t(key, vars = {}) {
  const text = STRINGS[current][key] ?? STRINGS.en[key] ?? key;
  return text.replace(/\{(\w+)\}/g, (_, name) => (vars[name] ?? ""));
}

/** Translate every element marked data-i18n (the static shell: nav, footer, dialog). */
export function applyStatic(root = document) {
  root.querySelectorAll("[data-i18n]").forEach((el) => { el.textContent = t(el.dataset.i18n); });
}

export function formatTime(iso) {
  if (!iso) return "";
  const locale = { en: "en-US", es: "es-US", zh: "zh-CN" }[current] || "en-US";
  return new Date(iso).toLocaleString(locale, { hour: "numeric", minute: "2-digit", month: "short", day: "numeric" });
}

export function formatClock(iso) {
  if (!iso) return "";
  const locale = { en: "en-US", es: "es-US", zh: "zh-CN" }[current] || "en-US";
  return new Date(iso).toLocaleTimeString(locale, { hour: "numeric", minute: "2-digit" });
}
