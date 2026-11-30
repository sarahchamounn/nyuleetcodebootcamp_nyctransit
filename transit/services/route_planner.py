"""Simple subway route planning on the static route graph.

Finds direct rides and one-transfer rides between two stations, ranked by the number of
stops ridden (plus a penalty per transfer). Good enough for a first version; a time-based
search (e.g. RAPTOR) using live arrivals is a stretch goal.
"""
from collections import defaultdict

from transit.models import RouteStop, Transfer

TRANSFER_PENALTY_STOPS = 4


def _load_graph():
    """{(route_id, direction): {station_id: sequence}}"""
    sequences = defaultdict(dict)
    for route_id, direction, station_id, seq in RouteStop.objects.values_list(
        "route_id", "direction", "station_id", "sequence"
    ):
        sequences[(route_id, direction)][station_id] = seq
    walk = defaultdict(set)
    for a, b in Transfer.objects.values_list("from_station_id", "to_station_id"):
        walk[a].add(b)
        walk[b].add(a)
    return sequences, walk


def _leg(route_id, direction, start, end, seqs):
    return {
        "route_id": route_id,
        "direction": direction,
        "from_station": start,
        "to_station": end,
        "stops": seqs[end] - seqs[start],
    }


def plan(origin, destination, max_results=3):
    if origin == destination:
        return []
    sequences, walk = _load_graph()
    options = []

    # 1) Direct rides
    for (route_id, direction), seqs in sequences.items():
        if origin in seqs and destination in seqs and seqs[origin] < seqs[destination]:
            leg = _leg(route_id, direction, origin, destination, seqs)
            options.append({"legs": [leg], "transfers": 0, "score": leg["stops"]})

    # 2) One transfer (same station, or a walking transfer between linked stations)
    first_legs = [(k, s) for k, s in sequences.items() if origin in s]
    second_legs = [(k, s) for k, s in sequences.items() if destination in s]
    for (r1, d1), s1 in first_legs:
        for (r2, d2), s2 in second_legs:
            if r1 == r2:
                continue
            for station, seq1 in s1.items():
                if seq1 <= s1[origin]:
                    continue
                for transfer_to in {station} | walk.get(station, set()):
                    if transfer_to in s2 and s2[transfer_to] < s2[destination]:
                        leg1 = _leg(r1, d1, origin, station, s1)
                        leg2 = _leg(r2, d2, transfer_to, destination, s2)
                        options.append(
                            {
                                "legs": [leg1, leg2],
                                "transfers": 1,
                                "score": leg1["stops"] + leg2["stops"] + TRANSFER_PENALTY_STOPS,
                            }
                        )

    # Keep the best option per route combination, then the best overall.
    best = {}
    for option in options:
        key = tuple((leg["route_id"], leg["direction"]) for leg in option["legs"])
        if key not in best or option["score"] < best[key]["score"]:
            best[key] = option
    return sorted(best.values(), key=lambda o: (o["score"], o["transfers"]))[:max_results]
