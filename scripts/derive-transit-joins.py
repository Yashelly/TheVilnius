#!/usr/bin/env python3
"""Derive block deadhead paths on the transit shape network (offline, stdlib only)."""
import hashlib
import heapq
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

SNAP_METRES = 5.0
MIN_GAP_METRES = 25.0
REVERSE_PENALTY = 1.2


def distance(a, b, mx, mz):
    return math.hypot((a[0] - b[0]) * mx, (a[1] - b[1]) * mz)


def point_at(shape, metre):
    if metre <= shape[0][2]:
        return [shape[0][0], shape[0][1]]
    for a, b in zip(shape, shape[1:]):
        if metre <= b[2]:
            span = b[2] - a[2]
            t = 0.0 if span <= 0 else (metre - a[2]) / span
            return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t]
    return [shape[-1][0], shape[-1][1]]


def derive(data, raw_bytes):
    patterns, shapes = data["patterns"], data["shapes"]
    latitudes = [v[1] for shape in shapes.values() for v in shape]
    lat0 = sum(latitudes) / len(latitudes) if latitudes else 54.7
    mx, mz = 111320 * math.cos(math.radians(lat0)), 111132
    # Coordinates are shared across shipped shape segments; quantization only removes JSON float noise.
    def key(point):
        return (round(point[0], 7), round(point[1], 7))

    vertices, graph = {}, defaultdict(list)
    # The vehicle changes service at its stop projection, often inside a long shape edge.
    # Split the edge at this metre rather than snapping the stop to a distant vertex.
    cuts = defaultdict(set)
    for pattern in patterns:
        for anchor in (pattern["matches"][0], pattern["matches"][-1]):
            if anchor:
                cuts[pattern["shape"]].add(anchor[0])
    for name, sequence in shapes.items():
        shape = sorted([*sequence, *([*point_at(sequence, m), m] for m in sorted(cuts[name]))], key=lambda v: v[2])
        for row in shape:
            p = [row[0], row[1]]
            vertices[key(p)] = p
        for a, b in zip(shape, shape[1:]):
            ka, kb = key(a), key(b)
            metres = distance(a, b, mx, mz)
            if metres < 0.01 or ka == kb:
                continue
            graph[ka].append((kb, metres, False))
            graph[kb].append((ka, metres * REVERSE_PENALTY, True))

    # Spatial grid bounds vertex lookup work while keeping the five metre snap exact.
    cell = 12.0
    bins = defaultdict(list)
    def xy(p): return (p[0] * mx, p[1] * mz)
    for k, p in vertices.items():
        x, y = xy(p)
        bins[(math.floor(x / cell), math.floor(y / cell))].append(k)

    def snap(point):
        x, y = xy(point); cx, cy = math.floor(x / cell), math.floor(y / cell)
        best = None
        for ix in range(cx - 1, cx + 2):
            for iy in range(cy - 1, cy + 2):
                for k in bins.get((ix, iy), ()):
                    d = distance(point, vertices[k], mx, mz)
                    if best is None or d < best[0]: best = (d, k)
        return best if best and best[0] <= SNAP_METRES else None

    def route(start, end):
        s, t = snap(start), snap(end)
        if s is None or t is None:
            return None, "endpoint_not_within_5m_of_shape_vertex"
        # Dijkstra's chosen predecessor tree also records whether any reversed segment was needed.
        dist = {s[1]: 0.0}; previous = {}; queue = [(0.0, s[1])]
        while queue:
            cost, here = heapq.heappop(queue)
            if cost != dist.get(here): continue
            if here == t[1]: break
            for there, weight, reversed_edge in graph.get(here, ()):
                candidate = cost + weight
                if candidate < dist.get(there, math.inf):
                    dist[there] = candidate
                    previous[there] = (here, reversed_edge)
                    heapq.heappush(queue, (candidate, there))
        if t[1] not in dist:
            return None, "no_connected_shape_path"
        chain, used_reverse, here = [t[1]], False, t[1]
        while here != s[1]:
            here, was_reverse = previous[here]
            used_reverse |= was_reverse
            chain.append(here)
        chain.reverse()
        points = [start]
        if distance(start, vertices[s[1]], mx, mz) > 0.05: points.append(vertices[s[1]])
        points.extend(vertices[k] for k in chain[1:-1])
        if distance(vertices[t[1]], end, mx, mz) > 0.05: points.append(vertices[t[1]])
        points.append(end)
        compact = []
        for p in points:
            if not compact or distance(compact[-1], p, mx, mz) > 0.05: compact.append(p)
        return (compact, used_reverse), None

    by_block = defaultdict(list)
    for trip in data.get("trips", []):
        if len(trip) > 6 and trip[6] is not None: by_block[trip[6]].append(trip)
    joins, unresolved, fallback = {}, [], []
    examined = set()
    for block, trips in by_block.items():
        trips.sort(key=lambda t: (t[5][0], t[0]))
        for before, after in zip(trips, trips[1:]):
            p_from, p_to = patterns[before[4]], patterns[after[4]]
            shape_from, shape_to = shapes[p_from["shape"]], shapes[p_to["shape"]]
            if not p_from["matches"][-1] or not p_to["matches"][0]:
                continue
            start = point_at(shape_from, p_from["matches"][-1][0])
            end = point_at(shape_to, p_to["matches"][0][0])
            gap = distance(start, end, mx, mz)
            if gap <= MIN_GAP_METRES: continue
            join_key = f"{before[4]}:{after[4]}"
            if join_key in examined:
                continue
            examined.add(join_key)
            result, reason = route(start, end)
            if reason:
                unresolved.append({"key": join_key, "from": start, "to": end,
                                   "gapMetres": round(gap, 1), "reason": reason})
            else:
                points, used_reverse = result
                joins[join_key] = points
                if used_reverse: fallback.append(join_key)
    return {"transitSha256": hashlib.sha256(raw_bytes).hexdigest(),
            "joins": joins, "unresolved": unresolved, "fallback": fallback}


def main(argv):
    if len(argv) != 2:
        print(f"Usage: {Path(argv[0]).name} timetable.json", file=sys.stderr)
        return 2
    source = Path(argv[1])
    raw = source.read_bytes()
    result = derive(json.loads(raw), raw)
    json.dump(result, sys.stdout, separators=(",", ":"), ensure_ascii=False)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
