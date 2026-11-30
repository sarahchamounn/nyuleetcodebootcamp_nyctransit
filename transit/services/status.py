"""Turn active alerts into one status per line for the Service Status Dashboard."""
from transit.models import Mode, Route, ServiceAlert

# (keyword in MTA alert_type, status label, severity). First match wins; higher severity wins per line.
RULES = [
    ("suspend", "Suspended", 4),
    ("delay", "Delays", 3),
    ("slow", "Delays", 3),
    ("reroute", "Service change", 2),
    ("express", "Service change", 2),
    ("local", "Service change", 2),
    ("change", "Service change", 2),
    ("no scheduled", "No scheduled service", 2),
    ("planned", "Planned work", 1),
    ("station notice", "Good service", 0),
    ("special", "Good service", 0),
]
GOOD = ("Good service", 0)


def classify(alert_type):
    lowered = (alert_type or "").lower()
    if not lowered:
        return ("Advisory", 1)
    for keyword, label, severity in RULES:
        if keyword in lowered:
            return (label, severity)
    return ("Advisory", 1)


def line_statuses(mode=Mode.SUBWAY):
    alerts = ServiceAlert.objects.filter(is_active=True, mode=mode)
    worst = {}
    alert_ids = {}
    for alert in alerts:
        label, severity = classify(alert.alert_type)
        for route_id in alert.route_ids:
            alert_ids.setdefault(route_id, []).append(alert.alert_id)
            if severity > worst.get(route_id, GOOD)[1]:
                worst[route_id] = (label, severity)

    routes = list(Route.objects.filter(mode=mode))
    route_ids = [r.route_id for r in routes] or sorted(alert_ids)
    meta = {r.route_id: r for r in routes}
    result = []
    for route_id in route_ids:
        label, severity = worst.get(route_id, GOOD)
        route = meta.get(route_id)
        result.append(
            {
                "route_id": route_id,
                "name": route.short_name if route else route_id,
                "color": f"#{route.color}" if route and route.color else None,
                "status": label,
                "severity": severity,
                "alert_ids": alert_ids.get(route_id, []),
            }
        )
    return result
