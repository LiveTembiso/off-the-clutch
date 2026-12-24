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

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "source_assets", "osm", "somerset_road.osm")
OUT_JSON = os.path.join(ROOT, "source_assets", "osm", "somerset_road.json")
OUT_TRES = os.path.join(ROOT, "data", "routes", "somerset_road.tres")

ORIGIN = (-33.9150, 18.4182)  # lat, lon: about the middle of the stretch
MAIN_WAYS = ["5020564", "150945575"]  # Somerset Road, two-way four-lane part
TOWARDS_CITY = True  # drive south-east, towards town, so Table Mountain is ahead
LANE_W = 3.2
END_STOP_BACK_M = 9.0  # the stop line before the junction at the far end
DRIVABLE = {"primary", "secondary", "tertiary", "residential", "unclassified", "service", "living_street"}
DEFAULT_LANES = {"primary": 2, "secondary": 2, "tertiary": 2, "residential": 2, "unclassified": 2}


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

    data = {
        "credit": "Street layout © OpenStreetMap contributors (ODbL)",
        "origin_lat_lon": ORIGIN,
        "lane_width": LANE_W,
        "main_line": main_line,
        "roads": roads,
        "buildings": buildings,
        "signals": signals,
    }
    with open(OUT_JSON, "w") as fh:
        json.dump(data, fh, separators=(",", ":"))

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
    stop_list = [along(s["at"]) for s in signals if 20.0 < along(s["at"]) < length - 20.0]
    stop_list.append(round(length - END_STOP_BACK_M, 1))
    stops = ", ".join(str(s) for s in stop_list)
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
        )
    print(f"roads {len(roads)}, buildings {len(buildings)}, signals {len(signals)} at {stops}, main {length:.0f} m")


if __name__ == "__main__":
    main()
