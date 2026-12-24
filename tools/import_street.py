#!/usr/bin/env python3
"""Turn an OpenStreetMap extract into the street data the game and the street builder use.

    python3 tools/import_street.py

Reads   source_assets/osm/somerset_road.osm        (© OpenStreetMap contributors, ODbL)
Writes  source_assets/osm/somerset_road.json       roads, buildings and signals in local metres
        data/routes/somerset_road.tres             the drivable centre line for the game

Local frame: x is east, y is north, in metres from ORIGIN. The game uses x east, -z north.
The ground is treated as flat; real Somerset Road rises about 6 m over this stretch.
"""
import json
import math
import os
import xml.etree.ElementTree as ET

from shapely.geometry import LineString, Point
from shapely.ops import unary_union

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "source_assets", "osm", "somerset_road.osm")
OUT_JSON = os.path.join(ROOT, "source_assets", "osm", "somerset_road.json")
OUT_TRES = os.path.join(ROOT, "data", "routes", "somerset_road.tres")
OUT_TURN = os.path.join(ROOT, "data", "routes", "somerset_road_left_into_alfred_street.tres")

ORIGIN = (-33.9150, 18.4182)  # lat, lon: about the middle of the stretch
MAIN_WAYS = ["5020564", "150945575"]  # Somerset Road, two-way four-lane part
TOWARDS_CITY = True  # drive south-east, towards town, so Table Mountain is ahead
LANE_W = 3.2
MAIN_KERB_EXTRA_M = 0.35  # same as tools/build_street.py
STOP_FROM_CROSSING_M = 4.5  # half the 3 m crossing plus the 3 m the rules ask for
STOP_FROM_SIDE_ROAD_M = 2.0
TURN_INTO_WAY = "704276007"  # Alfred Street
TURN_KEEP_LEFT_M = 0.9  # left of the side street's centre line
TURN_RADIUS_M = 5.0
TURN_DRIVE_ON_M = 60.0
END_STOP_BACK_M = 9.0  # the stop line before the junction at the far end
DRIVABLE = {"primary", "secondary", "tertiary", "residential", "unclassified", "service", "living_street"}
DEFAULT_LANES = {"primary": 2, "secondary": 2, "tertiary": 2, "residential": 2, "unclassified": 2}


def write_turn_route(shape, roads, length):
    """The demo drive: along the kerb lane, then left into Alfred Street (one-way, away from Somerset Road)."""
    side = next(r for r in roads if r["id"] == TURN_INTO_WAY)
    lane = shape.parallel_offset(LANE_W * 1.5, "left")
    into = LineString(side["line"]).parallel_offset(TURN_KEEP_LEFT_M, "left")
    corner = lane.intersection(into)
    corner = corner if corner.geom_type == "Point" else list(corner.geoms)[0]
    before, after = lane.project(corner), into.project(corner)
    path = [lane.interpolate(s) for s in [i * 5.0 for i in range(int((before - TURN_RADIUS_M) // 5.0) + 1)]]
    p0, p2 = lane.interpolate(before - TURN_RADIUS_M), into.interpolate(after + TURN_RADIUS_M)
    for i in range(13):  # a smooth corner between the two straight lines
        u = i / 12
        path.append(Point((1 - u) ** 2 * p0.x + 2 * u * (1 - u) * corner.x + u**2 * p2.x,
                          (1 - u) ** 2 * p0.y + 2 * u * (1 - u) * corner.y + u**2 * p2.y))
    s = after + TURN_RADIUS_M + 5.0
    while s < min(into.length, after + TURN_RADIUS_M + TURN_DRIVE_ON_M):
        path.append(into.interpolate(s))
        s += 5.0
    pts = ", ".join(f"{round(q.x, 2)}, 0, {round(-q.y, 2)}" for q in path)
    turn_at = round(LineString([(q.x, q.y) for q in path]).project(p0), 1)
    with open(OUT_TURN, "w") as fh:
        fh.write(
            '[gd_resource type="Resource" script_class="StreetRoute" format=3]\n\n'
            '[ext_resource type="Script" path="res://world/shared/street_route.gd" id="1_route"]\n\n'
            "[resource]\n"
            'script = ExtResource("1_route")\n'
            'display_name = "Somerset Road, then left into Alfred Street"\n'
            'credit = "Street layout © OpenStreetMap contributors"\n'
            f"centre_line = PackedVector3Array({pts})\n"
            "centre_line_is_path = true\n"
            f"lane_width_m = {LANE_W}\n"
            "lanes_each_way = 1\n"
            "speed_limit_kmh = 60.0\n"
            f"turn_at_m = {turn_at}\n"
            f"turn_length_m = {round(TURN_RADIUS_M * 2.2, 1)}\n"
            "turn_is_left = true\n"
            f'turn_into_name = "{side["name"]}"\n'
        )
    print(f"turn route: {len(path)} points, turn starts at {turn_at} m into {side['name']}")


def main():
    root = ET.parse(SRC).getroot()
    k = 111320.0
    cos0 = math.cos(math.radians(ORIGIN[0]))

    def xy(node):
        return (
            round((float(node.get("lon")) - ORIGIN[1]) * k * cos0, 2),
            round((float(node.get("lat")) - ORIGIN[0]) * k, 2),
        )

    nodes = {n.get("id"): n for n in root.findall("node")}
    pos = {i: xy(n) for i, n in nodes.items()}
    ways = {}
    for w in root.findall("way"):
        ways[w.get("id")] = (
            [nd.get("ref") for nd in w.findall("nd")],
            {t.get("k"): t.get("v") for t in w.findall("tag")},
        )

    main_ids = []
    for wid in MAIN_WAYS:
        refs = ways[wid][0]
        main_ids += refs if not main_ids else refs[1:]
    if TOWARDS_CITY:
        main_ids.reverse()
    main_line = [pos[i] for i in main_ids]

    roads = []
    for wid, (refs, tags) in ways.items():
        kind = tags.get("highway")
        if kind not in DRIVABLE or tags.get("area") == "yes":
            continue
        if kind == "service" and tags.get("service") in ("parking_aisle", "driveway"):
            continue
        lanes = int(tags.get("lanes", DEFAULT_LANES.get(kind, 1)))
        width = lanes * LANE_W if kind != "service" else 4.5
        if kind == "residential":
            width = 6.5
        roads.append(
            {
                "id": wid,
                "name": tags.get("name", ""),
                "kind": kind,
                "lanes": lanes,
                "oneway": tags.get("oneway") == "yes",
                "width": width,
                "main": wid in MAIN_WAYS,
                "line": [pos[i] for i in refs],
            }
        )

    buildings = []
    for wid, (refs, tags) in ways.items():
        if "building" not in tags or len(refs) < 4 or refs[0] != refs[-1]:
            continue
        levels = tags.get("building:levels")
        buildings.append(
            {
                "id": wid,
                "name": tags.get("name", ""),
                "levels": int(float(levels)) if levels else 0,
                "ring": [pos[i] for i in refs[:-1]],
            }
        )

    signals = []
    for i in main_ids:
        tags = {t.get("k"): t.get("v") for t in nodes[i].findall("tag")}
        if tags.get("highway") == "traffic_signals":
            signals.append({"node": i, "at": pos[i], "pedestrian": tags.get("button_operated") == "yes"})

    # distance of each signal along the main line
    def along(p):
        best, run, out = 1e9, 0.0, 0.0
        for a, b in zip(main_line, main_line[1:]):
            seg = math.dist(a, b)
            t = max(0.0, min(1.0, ((p[0] - a[0]) * (b[0] - a[0]) + (p[1] - a[1]) * (b[1] - a[1])) / seg**2))
            d = math.dist(p, (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])))
            if d < best:
                best, out = d, run + t * seg
            run += seg
        return round(out, 1)

    pts = ", ".join(f"{x}, 0, {-y}" for x, y in main_line)
    length = sum(math.dist(a, b) for a, b in zip(main_line, main_line[1:]))
    # signals at the two ends are not crossings on this stretch; the junction at the far end gets a stop line
    crossings = [along(s["at"]) for s in signals if 20.0 < along(s["at"]) < length - 20.0]
    junction_stop = round(length - END_STOP_BACK_M, 1)

    # Where side roads open onto the main road, as (from, to) distances along it, either side.
    shape = LineString(main_line)
    parts = []
    for road in roads:
        extra = MAIN_KERB_EXTRA_M * 2 if road["main"] else 0.4
        parts.append(LineString(road["line"]).buffer((road["width"] + extra) / 2, cap_style=2, join_style=1))
    surface = unary_union(parts).buffer(1.2).buffer(-1.2)
    kerb = LANE_W * 2 + MAIN_KERB_EXTRA_M
    mouths = []
    for side in (1, -1):
        s, start = 0.0, None
        while s <= length:
            here, ahead = shape.interpolate(max(s - 0.5, 0.0)), shape.interpolate(min(s + 0.5, length))
            dx, dy = ahead.x - here.x, ahead.y - here.y
            norm = math.hypot(dx, dy)
            mid = shape.interpolate(s)
            probe = Point(mid.x - dy / norm * side * (kerb + 1.2), mid.y + dx / norm * side * (kerb + 1.2))
            inside = surface.contains(probe)
            if inside and start is None:
                start = s
            if not inside and start is not None:
                mouths.append((round(start, 1), round(s, 1)))
                start = None
            s += 0.25
    mouths.sort()

    # A stop line always comes BEFORE any side road that opens between it and the crossing: a driver must
    # never wait inside a junction. It stays 2 m back from the side road's edge (the rule allows 1.2 to 15 m).
    def stop_before(crossing, direction):
        stop = crossing - direction * STOP_FROM_CROSSING_M
        moved = True
        while moved:
            moved = False
            for a, b in mouths:
                lo, hi = (stop - 1.2, crossing) if direction > 0 else (crossing, stop + 1.2)
                if b > lo and a < hi:
                    wanted = a - STOP_FROM_SIDE_ROAD_M if direction > 0 else b + STOP_FROM_SIDE_ROAD_M
                    if (direction > 0 and wanted < stop) or (direction < 0 and wanted > stop):
                        stop, moved = wanted, True
        return round(stop, 1)

    stop_lines = [{"crossing": c, "forward": stop_before(c, 1), "backward": stop_before(c, -1)} for c in crossings]
    data = {
        "credit": "Street layout © OpenStreetMap contributors (ODbL)",
        "origin_lat_lon": ORIGIN,
        "lane_width": LANE_W,
        "main_line": main_line,
        "roads": roads,
        "buildings": buildings,
        "signals": signals,
        "stop_lines": stop_lines,
        "junction_stop": junction_stop,
        "side_road_mouths": mouths,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))

    stops = ", ".join(str(s) for s in crossings + [junction_stop])
    forward = ", ".join(str(s["forward"]) for s in stop_lines) + f", {junction_stop}"
    backward = ", ".join(str(s["backward"]) for s in stop_lines) + ", -1.0"
    spans = ", ".join(f"{a}, {b}" for a, b in mouths)
    os.makedirs(os.path.dirname(OUT_TRES), exist_ok=True)
    with open(OUT_TRES, "w") as fh:
        fh.write(
            '[gd_resource type="Resource" script_class="StreetRoute" format=3]\n\n'
            '[ext_resource type="Script" path="res://world/shared/street_route.gd" id="1_route"]\n\n'
            "[resource]\n"
            'script = ExtResource("1_route")\n'
            'display_name = "Somerset Road, Green Point"\n'
            'credit = "Street layout © OpenStreetMap contributors"\n'
            f"centre_line = PackedVector3Array({pts})\n"
            f"lane_width_m = {LANE_W}\n"
            "lanes_each_way = 2\n"
            "speed_limit_kmh = 60.0\n"
            f"signal_distances_m = PackedFloat32Array({stops})\n"
            f"forward_stop_lines_m = PackedFloat32Array({forward})\n"
            f"backward_stop_lines_m = PackedFloat32Array({backward})\n"
            f"side_road_spans_m = PackedFloat32Array({spans})\n"
        )
    write_turn_route(shape, roads, length)
    print(f"roads {len(roads)}, buildings {len(buildings)}, main {length:.0f} m, stop lines {stop_lines}, mouths {mouths}")


if __name__ == "__main__":
    main()
