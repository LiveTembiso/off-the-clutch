#!/usr/bin/env python3
"""Build the Somerset Road street model from the imported street data.

    python3 tools/build_street.py          (needs: pip install bpy shapely mapbox_earcut)

Reads   source_assets/osm/somerset_road.json, source_assets/textures/*.png
Writes  world/cape_town/streets/somerset_road/somerset_road.glb
        source_assets/blender/somerset_road.blend

Blender frame: x east, y north, z up, metres. The glTF export turns that into the game's
x east, y up, -z north. Objects ending in -col get a static collider when Godot imports them.
"""
import hashlib
import json
import math
import os
import sys

import bpy  # isort: skip  (bmesh only exists once bpy is loaded)
import bmesh
import mapbox_earcut as earcut
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import road_rules as rules  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "source_assets", "osm", "somerset_road.json")
TEX = os.path.join(ROOT, "source_assets", "textures")
OUT_GLB = os.path.join(ROOT, "world", "cape_town", "streets", "somerset_road", "somerset_road.glb")
OUT_BLEND = os.path.join(ROOT, "source_assets", "blender", "somerset_road.blend")

REGION_M = 130.0  # how far from the main road the model reaches
KERB_M = 0.15
PAINT_Z = 0.015
TILE_M = 4.0
FACADE_W, FACADE_H = 8.0, 6.4
FLOOR_M = 3.2
GROUND_FLOOR_M = 3.6
PARAPET_M = 0.6
VERANDA_M = 2.4
KERB_TOP_M = 0.3
MAIN_KERB_EXTRA_M = 0.35  # channel between the outer lane and the kerb face
PAVEMENT_M = 3.4  # kerb to shopfront where the game fills a gap in the street wall
BRICK_TILE_M = 2.0
BACKDROP_M = 2400.0  # the mountain backdrop stands this far away, scaled to look right from the road
SPEED_SIGNS_M = (165.0,)
END_STOP_BACK_M = 9.0  # stop line before the junction at the far end


def material(name, image=None, color=(0.8, 0.8, 0.8), rough=0.9, emission=None, cutout=False, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = not cutout  # one-sided unless it is foliage
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    if image:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEX, image))
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if cutout:  # Godot switches these to alpha scissor when the street loads
            mat.node_tree.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Metallic"].default_value = metallic
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


class Builder:
    """Collects faces for one object; every face has a material slot and UVs."""

    def __init__(self, name, materials):
        self.name, self.materials = name, materials
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def face(self, points, uvs, slot=0):
        verts = [self.bm.verts.new(p) for p in points]
        try:
            face = self.bm.faces.new(verts)
        except ValueError:
            return
        face.material_index = slot
        for loop, uv in zip(face.loops, uvs):
            loop[self.uv].uv = uv

    def flat_polygon(self, poly, z, slot=0, tile=TILE_M):
        poly = orient(poly, 1.0)
        rings = [np.array(poly.exterior.coords[:-1])] + [np.array(r.coords[:-1]) for r in poly.interiors]
        verts = np.vstack(rings)
        ends = np.cumsum([len(r) for r in rings]).astype(np.uint32)
        tris = earcut.triangulate_float64(verts, ends).reshape(-1, 3)
        for a, b, c in tris:
            pts = [verts[a], verts[b], verts[c]]
            self.face([(p[0], p[1], z) for p in pts], [(p[0] / tile, p[1] / tile) for p in pts], slot)

    def wall(self, a, b, z0, z1, slot, u0, tile_w, tile_h):
        length = math.dist(a, b)
        self.panel(a, b, z0, z1, slot, u0 / tile_w, (u0 + length) / tile_w, z0 / tile_h, z1 / tile_h)
        return u0 + length

    def panel(self, a, b, z0, z1, slot, u0, u1, v0, v1):
        self.face([(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
                  [(u0, v0), (u1, v0), (u1, v1), (u0, v1)], slot)

    def prism(self, a, b, depth, z0, z1, slot=0):
        """A block standing on the line a-b, reaching depth metres to the right of it."""
        d = np.array(b, float) - np.array(a, float)
        n = np.array([d[1], -d[0]]) / np.linalg.norm(d) * depth
        ring = [tuple(a), tuple(b), tuple(np.array(b) + n), tuple(np.array(a) + n)]
        for i in range(4):
            self.panel(ring[(i + 1) % 4], ring[i], z0, z1, slot, 0, 1, 0, 1)
        self.face([(p[0], p[1], z1) for p in ring[::-1]], [(0, 0), (1, 0), (1, 1), (0, 1)], slot)
        self.face([(p[0], p[1], z0) for p in ring], [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    def limb(self, p0, p1, r0, r1, slot=0, sides=6):
        """A tapered branch between two points."""
        p0, p1 = np.array(p0, float), np.array(p1, float)
        axis = (p1 - p0) / np.linalg.norm(p1 - p0)
        side = np.cross(axis, [0.0, 0.0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0.0, 0.0])
        side /= np.linalg.norm(side)
        up = np.cross(axis, side)
        ring = [side * math.cos(i * math.tau / sides) + up * math.sin(i * math.tau / sides) for i in range(sides)]
        for i in range(sides):
            a, b = ring[i], ring[(i + 1) % sides]
            self.face([tuple(p0 + b * r0), tuple(p0 + a * r0), tuple(p1 + a * r1), tuple(p1 + b * r1)],
                      [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    def card(self, centre, size, rng, slot=0):
        """A square facing a random way, for leaf clusters."""
        normal = rng.normal(size=3)
        normal /= np.linalg.norm(normal)
        side = np.cross(normal, [0.0, 0.0, 1.0])
        side /= np.linalg.norm(side)
        up = np.cross(normal, side)
        c = np.array(centre, float)
        h = size / 2
        self.face([tuple(c - side * h - up * h), tuple(c + side * h - up * h), tuple(c + side * h + up * h),
                   tuple(c - side * h + up * h)], [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    def box(self, centre, size, slot=0):
        cx, cy, cz = centre
        sx, sy, sz = (s / 2 for s in size)
        c = [(cx + dx * sx, cy + dy * sy, cz + dz * sz) for dz in (-1, 1) for dy in (-1, 1) for dx in (-1, 1)]
        for quad in ((0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (1, 3, 7, 5), (3, 2, 6, 7), (2, 0, 4, 6)):
            self.face([c[i] for i in quad], [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    def tube(self, base, radius, height, slot=0, sides=8, top_radius=None):
        top_radius = radius if top_radius is None else top_radius
        ring = [(math.cos(i * math.tau / sides), math.sin(i * math.tau / sides)) for i in range(sides)]
        for i in range(sides):
            a, b = ring[i], ring[(i + 1) % sides]
            self.face(
                [(base[0] + a[0] * radius, base[1] + a[1] * radius, base[2]),
                 (base[0] + b[0] * radius, base[1] + b[1] * radius, base[2]),
                 (base[0] + b[0] * top_radius, base[1] + b[1] * top_radius, base[2] + height),
                 (base[0] + a[0] * top_radius, base[1] + a[1] * top_radius, base[2] + height)],
                [(0, 0), (1, 0), (1, 1), (0, 1)], slot)

    def blob(self, centre, radius, slot=0, seed=0):
        """A lumpy ball, for tree crowns."""
        rng = np.random.default_rng(seed)
        made = bmesh.ops.create_icosphere(self.bm, subdivisions=2, radius=radius)["verts"]
        faces = set()
        for vert in made:
            vert.co *= 1.0 + float(rng.uniform(-0.16, 0.16))
            vert.co.z *= 0.82
            vert.co.x += centre[0]
            vert.co.y += centre[1]
            vert.co.z += centre[2]
            faces.update(vert.link_faces)
        for face in faces:
            face.material_index = slot

    def finish(self, smooth=False):
        if not smooth:
            bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=0.0005)
        mesh = bpy.data.meshes.new(self.name)
        self.bm.to_mesh(mesh)
        self.bm.free()
        for mat in self.materials:
            mesh.materials.append(mat)
        if smooth:
            for poly in mesh.polygons:
                poly.use_smooth = True
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        return obj


class MainLine:
    """The main road's centre line, measured by distance from its start."""

    def __init__(self, points):
        self.pts = [np.array(p, float) for p in points]
        self.cum = [0.0]
        for a, b in zip(self.pts, self.pts[1:]):
            self.cum.append(self.cum[-1] + float(np.linalg.norm(b - a)))
        self.length = self.cum[-1]

    def at(self, s, offset=0.0):
        """Point at distance s; offset is metres to the LEFT of the direction of travel."""
        s = min(max(s, 0.0), self.length)
        i = max(0, min(len(self.pts) - 2, int(np.searchsorted(self.cum, s, side="right")) - 1))
        a, b = self.pts[i], self.pts[i + 1]
        d = (b - a) / np.linalg.norm(b - a)
        p = a + d * (s - self.cum[i]) + np.array([-d[1], d[0]]) * offset
        return float(p[0]), float(p[1])

    def strip(self, builder, s0, s1, offset, width, slot=0, step=2.0):
        stations = [s0] + [c for c in self.cum if s0 < c < s1] + [s1]
        dense = []
        for a, b in zip(stations, stations[1:]):
            n = max(1, int(math.ceil((b - a) / step)))
            dense += [a + (b - a) * i / n for i in range(n)]
        dense.append(s1)
        for a, b in zip(dense, dense[1:]):
            quad = [self.at(a, offset - width / 2), self.at(b, offset - width / 2),
                    self.at(b, offset + width / 2), self.at(a, offset + width / 2)]
            builder.face([(p[0], p[1], PAINT_Z) for p in quad], [(0, 0), (1, 0), (1, 1), (0, 1)], slot)


def polygons(geom, min_area=0.5):
    if geom.is_empty:
        return []
    return [g for g in getattr(geom, "geoms", [geom]) if isinstance(g, Polygon) and g.area > min_area]


def pick(key, options):
    return options[int(hashlib.md5(str(key).encode()).hexdigest(), 16) % len(options)]


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    data = json.load(open(DATA))
    line = MainLine(data["main_line"])
    lane = data["lane_width"]
    region = LineString(data["main_line"]).buffer(REGION_M, cap_style=1)

    # --- ground plan -------------------------------------------------------------------------
    road_parts = []
    for road in data["roads"]:
        shape = LineString(road["line"])
        if not shape.intersects(region):
            continue
        width = road["width"] + (MAIN_KERB_EXTRA_M * 2 if road["main"] else 0.4)
        road_parts.append(shape.buffer(width / 2, cap_style=2, join_style=1))
    roads = unary_union(road_parts).buffer(1.2).buffer(-1.2).intersection(region)
    paving = region.difference(roads)

    asphalt = material("Asphalt", "asphalt.png", rough=0.92)
    brick = material("BrickPaving", "brick_paving.png", rough=0.88)
    kerb = material("Kerb", color=(0.4, 0.4, 0.39), rough=0.8)
    white = material("PaintWhite", color=(0.86, 0.86, 0.84), rough=0.6)
    yellow = material("PaintYellow", color=(0.92, 0.62, 0.04), rough=0.6)

    road_b = Builder("Road-col", [asphalt])
    for poly in polygons(roads):
        road_b.flat_polygon(poly, 0.0)
    road_b.finish()

    pave_b = Builder("Pavement-col", [brick, kerb])
    kerb_zone = roads.buffer(KERB_TOP_M)
    for poly in polygons(paving.difference(kerb_zone)):
        pave_b.flat_polygon(poly, KERB_M, tile=BRICK_TILE_M)
    for poly in polygons(paving.intersection(kerb_zone), min_area=0.02):
        pave_b.flat_polygon(poly, KERB_M, slot=1)
    for poly in polygons(paving):
        poly = orient(poly, 1.0)
        for ring in [poly.exterior] + list(poly.interiors):
            pts = list(ring.coords)
            u = 0.0
            for a, b in zip(pts, pts[1:]):
                u = pave_b.wall(a, b, 0.0, KERB_M, 1, u, 1.0, 1.0)
    pave_b.finish()

    far = Builder("FarGround", [material("FarGround", color=(0.33, 0.36, 0.33), rough=1.0)])
    far.flat_polygon(Point(0, 0).buffer(BACKDROP_M * 1.1, 24).difference(region.buffer(-0.5)), -0.02)
    far.finish()

    # --- road paint, from docs/road_rules.md (numbers in tools/road_rules.py) -----------------------
    stops = [s["at"] for s in data["signals"]]
    stop_s = sorted({round(LineString(data["main_line"]).project(Point(p)), 1) for p in stops})
    crossing_s = [s for s in stop_s if 20.0 < s < line.length - 20.0]
    junction_stop_s = round(line.length - END_STOP_BACK_M, 1)
    stop_s = crossing_s + [junction_stop_s]
    paint = Builder("Markings", [white, yellow])
    half = lane * 2
    edge = half + MAIN_KERB_EXTRA_M  # kerb face, measured from the centre line
    crossing_half = rules.CROSSING_WIDTH_M / 2
    # stop lines come from the importer, which keeps them before any side road (see docs/road_rules.md)
    fwd = {round(e["crossing"], 1): e["forward"] for e in data["stop_lines"]}
    bwd = {round(e["crossing"], 1): e["backward"] for e in data["stop_lines"]}

    def spans(blocked, start=0.0, end=None):
        """The stretches of road left over once the blocked (from, to) pairs are taken out."""
        out, at = [], start
        for a, b in sorted(blocked):
            if a > at:
                out.append((at, min(a, end or line.length)))
            at = max(at, b)
        if at < (end or line.length):
            out.append((at, end or line.length))
        return [(a, b) for a, b in out if b - a > 0.2]

    def dashes(a, b, offset, width, pattern):
        stroke, gap = pattern
        s = a
        while s + stroke <= b:
            line.strip(paint, s, s + stroke, offset, width)
            s += stroke + gap

    # nothing is painted through a crossing, between its two stop lines
    boxes = [(fwd[c], bwd[c]) for c in crossing_s] + [(junction_stop_s, line.length)]
    # RM1 no overtaking line: solid for 27 m before every stop line, in both directions
    solid = [(fwd[c] - rules.NO_OVERTAKING_BEFORE_STOP_M, fwd[c]) for c in crossing_s]
    solid += [(bwd[c], bwd[c] + rules.NO_OVERTAKING_BEFORE_STOP_M) for c in crossing_s]
    solid.append((junction_stop_s - rules.NO_OVERTAKING_BEFORE_STOP_M, junction_stop_s))
    solid.append((0.0, rules.NO_OVERTAKING_BEFORE_STOP_M))  # the signalled junction this stretch starts at
    for a, b in solid:
        line.strip(paint, max(a, 0.0), min(b, line.length), 0.0, rules.LINE_M)
    # WM3 dividing line between the opposing directions (multi-lane form), where it is not solid
    for a, b in spans(boxes + solid):
        dashes(a, b, 0.0, rules.MULTI_LANE_DIVIDING_M, rules.DIVIDING_MULTI_LANE)
    # GM1 lane lines between lanes going the same way
    for a, b in spans(boxes):
        for offset in (-lane, lane):
            dashes(a, b, offset, rules.LINE_M, rules.LANE_LINE_URBAN)
    # RM4.1 yellow left edge line, 150 mm in from the kerb, left out across side-road mouths
    for side in (1, -1):
        mouths, s = [], 0.0
        while s < line.length:
            if roads.contains(Point(line.at(s, side * (edge + 1.2)))):
                mouths.append((s - 0.5, s + 1.0))
            s += 0.5
        offset = side * (edge - rules.EDGE_LINE_FROM_EDGE_M - rules.LINE_M / 2)
        for a, b in spans(boxes + mouths):
            line.strip(paint, a, b, offset, rules.LINE_M, slot=1)
    # RTM3 crossing lines and RTM1 stop lines; a stop line covers its own approach only
    approach_mid, approach_w = (edge + rules.LINE_M / 2) / 2, edge - rules.LINE_M / 2
    for c in crossing_s:
        for ds in (-crossing_half, crossing_half):
            line.strip(paint, c + ds - rules.CROSSING_LINE_M / 2, c + ds + rules.CROSSING_LINE_M / 2, 0.0, edge * 2)
        line.strip(paint, fwd[c] - rules.STOP_LINE_M / 2, fwd[c] + rules.STOP_LINE_M / 2,
                   approach_mid, approach_w)
        line.strip(paint, bwd[c] - rules.STOP_LINE_M / 2, bwd[c] + rules.STOP_LINE_M / 2,
                   -approach_mid, approach_w)
    line.strip(paint, junction_stop_s - rules.STOP_LINE_M / 2, junction_stop_s + rules.STOP_LINE_M / 2,
               approach_mid, approach_w)
    paint.finish()

    # --- buildings: coloured plaster, a shop floor, upper floors, parapet, and verandas on the main road --
    names = ["sage", "salmon", "red", "bluegrey", "mustard", "cream", "pink", "white"]
    weighted = [0, 0, 1, 1, 2, 3, 3, 4, 5, 6, 7]  # white is the rarest
    upper = [material(f"Facade{n.title()}Upper", f"facade_{n}_upper.png", rough=0.85) for n in names]
    ground = [material(f"Facade{n.title()}Ground", f"facade_{n}_ground.png", rough=0.85) for n in names]
    trim = material("Trim", color=(0.9, 0.9, 0.87), rough=0.7)
    roof = material("Roof", "roof.png", rough=0.95)
    rail = material("Railing", color=(0.08, 0.08, 0.09), rough=0.5, metallic=0.6)
    build = Builder("Buildings-col", upper + ground + [trim, roof])
    awnings = [material(f"Awning{i}", color=c, rough=0.9) for i, c in
               enumerate([(0.12, 0.25, 0.2), (0.45, 0.1, 0.09), (0.1, 0.16, 0.3)])]
    extras = Builder("Verandas", [trim, rail, roof] + awnings)
    trim_slot, roof_slot = len(names) * 2, len(names) * 2 + 1
    keep_clear = roads.buffer(1.5)
    main_shape = LineString(data["main_line"])
    footprints, veranda_shapes = [], []
    lots = []  # (footprint, key, floors given by the map or 0)
    for b in data["buildings"]:
        if len(b["ring"]) < 3:
            continue
        shape = Polygon(b["ring"]).buffer(0)
        if shape.is_empty or not shape.intersects(region):
            continue
        for poly in polygons(shape.difference(keep_clear)):
            poly = orient(poly.simplify(0.25), 1.0)
            if poly.area >= 12.0:
                lots.append((poly, b["id"], b["levels"]))
    # Fill gaps in the street wall along the main road. These buildings are invented, not mapped.
    taken = unary_union([lot[0] for lot in lots]).buffer(1.5)
    blocked = roads.buffer(2.0)
    front = edge + PAVEMENT_M
    for side in (1, -1):
        s, n = 4.0, 0
        while s < line.length - 12.0:
            width = pick((side, n, "w"), [8.0, 9.5, 11.0, 12.5])
            depth = pick((side, n, "d"), [9.0, 11.0, 13.0])
            corners = [line.at(s, side * front), line.at(s + width, side * front),
                       line.at(s + width, side * (front + depth)), line.at(s, side * (front + depth))]
            lot = orient(Polygon(corners).buffer(0), 1.0)
            n += 1
            if lot.is_valid and not lot.intersects(taken) and not lot.intersects(blocked):
                lots.append((lot, f"infill{side}{n}", 0))
                s += width
            else:
                s += 2.0
    for poly, key, levels in lots:
        floors = levels or pick(key, [2, 2, 2, 3, 3, 3, 4])
        floors = max(2, min(floors, 6))
        colour = pick(str(key) + "c", weighted)
        z_ground, z_first = KERB_M, KERB_M + GROUND_FLOOR_M
        z_top = z_first + (floors - 1) * FLOOR_M
        footprints.append(poly)
        for ring in [poly.exterior] + list(poly.interiors):
            pts = list(ring.coords)
            for a, c in zip(pts, pts[1:]):
                length = math.dist(a, c)
                if length < 0.05:
                    continue
                bays = max(1, round(length / FACADE_W)) if length > 3.0 else length / FACADE_W
                build.panel(a, c, z_ground, z_first, len(names) + colour, 0, bays, 0, 1)
                build.panel(a, c, z_first, z_top, colour, 0, bays, 0, (floors - 1) / 2)
                build.panel(a, c, z_top, z_top + PARAPET_M, trim_slot, 0, 1, 0, 1)
                # veranda where a long wall faces the main road
                mid = Point((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
                to_road = main_shape.distance(mid) - edge
                near = main_shape.interpolate(main_shape.project(mid))
                out = np.array([c[1] - a[1], -(c[0] - a[0])]) / length
                towards = np.array([near.x - mid.x, near.y - mid.y])
                facing = float(out @ towards) / max(np.linalg.norm(towards), 0.01)
                depth = min(VERANDA_M, to_road - 0.9)
                wants = pick(str(key) + "v", [True, True, False])
                if wants and length >= 6.0 and facing > 0.75 and 1.4 <= depth and to_road < 9.0:
                    deck = z_first - 0.12
                    extras.prism(a, c, depth, deck - 0.14, deck, 0)
                    edge_a, edge_c = np.array(a) + out * (depth - 0.12), np.array(c) + out * (depth - 0.12)
                    posts = max(2, round(length / 3.0) + 1)
                    for i in range(posts):
                        p = edge_a + (edge_c - edge_a) * i / (posts - 1)
                        along = (edge_c - edge_a) / length * 0.06
                        extras.prism(p - along, p + along, 0.12, z_ground, deck - 0.14, 0)
                        extras.prism(p - along * 0.4, p + along * 0.4, 0.05, deck, deck + 1.0, 1)
                    for z in (deck + 0.5, deck + 0.98):
                        extras.prism(edge_a, edge_c, 0.04, z, z + 0.04, 1)
                    veranda_shapes.append(LineString([a, c]).buffer(depth + 0.3, cap_style=2))
                elif not wants and length >= 4.0 and facing > 0.75 and to_road < 9.0:
                    # a shop awning instead of a veranda
                    reach = min(1.5, to_road - 1.0)
                    if reach > 0.6:
                        awn_a, awn_c = np.array(a) + out * reach, np.array(c) + out * reach
                        tint = pick(str(key) + "a", [3, 4, 5])
                        extras.face([(a[0], a[1], z_first - 0.35), (c[0], c[1], z_first - 0.35),
                                     (awn_c[0], awn_c[1], z_first - 0.95), (awn_a[0], awn_a[1], z_first - 0.95)][::-1],
                                    [(0, 0), (1, 0), (1, 1), (0, 1)], tint)
                        extras.panel(tuple(awn_a), tuple(awn_c), z_first - 1.15, z_first - 0.95, tint, 0, 1, 0, 1)
        build.flat_polygon(poly, z_top + 0.05, slot=roof_slot, tile=8.0)
    build.finish()
    extras.finish()
    built = unary_union(footprints + veranda_shapes).buffer(0.8)

    # --- street lights, trees and a speed sign along the main road --------------------------
    metal = material("LampPost", color=(0.25, 0.27, 0.29), rough=0.5, metallic=0.7)
    lamp = material("LampHead", color=(0.9, 0.9, 0.85), rough=0.4)
    trunk = material("TreeTrunk", color=(0.27, 0.2, 0.15), rough=0.95)
    leaves = material("TreeLeaves", "leaves.png", rough=0.9, cutout=True)
    dense = material("TreeCore", color=(0.06, 0.15, 0.05), rough=1.0)
    posts = Builder("StreetLights", [metal, lamp])
    trees = Builder("Trees", [trunk, dense])
    crowns = Builder("TreeLeaves", [leaves])
    free = paving.difference(built)
    rng = np.random.default_rng(11)
    s, count = 9.0, 0
    while s < line.length - 6.0:
        for side in (1, -1):
            at = line.at(s, side * (half + 1.0))
            if count % 2 == 0 and free.contains(Point(at)) and all(abs(s - c) > 6.0 for c in stop_s):
                inward = np.array(line.at(s, side * (half - 1.2))) - np.array(at)
                inward /= np.linalg.norm(inward)
                posts.tube((at[0], at[1], KERB_M), 0.09, 8.0, 0, top_radius=0.06)
                tip = (at[0] + inward[0] * 1.8, at[1] + inward[1] * 1.8)
                posts.limb((at[0], at[1], KERB_M + 7.95), (tip[0], tip[1], KERB_M + 8.2), 0.05, 0.04, 0)
                posts.box((tip[0], tip[1], KERB_M + 8.17), (0.55, 0.55, 0.1), 1)
            spot = line.at(s + 7.0, side * (half + 1.5))
            if free.contains(Point(spot).buffer(0.5)) and all(abs(s + 7.0 - c) > 5.0 for c in stop_s):
                size = float(rng.uniform(0.85, 1.2))
                base = np.array([spot[0], spot[1], KERB_M])
                fork = base + [0, 0, 2.7 * size]
                trees.limb(base, fork, 0.12 * size, 0.08 * size, 0, sides=7)
                crown = base + [0, 0, 4.7 * size]
                for _ in range(4):
                    tip = crown + rng.normal(size=3) * [1.1, 1.1, 0.5] * size
                    trees.limb(fork, tip, 0.06 * size, 0.02, 0)
                trees.blob(tuple(crown), 1.25 * size, 1, seed=count)
                for _ in range(64):
                    offset = rng.normal(size=3)
                    offset = offset / np.linalg.norm(offset) * rng.uniform(0.7, 1.0) * [2.1, 2.1, 1.6] * size
                    crowns.card(crown + offset, 1.5 * size, rng)
        count += 1
        s += 14.0
    for sign_s in SPEED_SIGNS_M:  # speed limit signs face the drivers coming towards them
        at, ahead = np.array(line.at(sign_s, half + 0.8)), np.array(line.at(sign_s + 1.0, half + 0.8))
        forward = ahead - at
        left = np.array([-forward[1], forward[0]])
        posts.tube((at[0], at[1], KERB_M), 0.035, 2.75, 0, sides=8)
        centre = np.array([at[0], at[1], KERB_M + 2.45]) - np.array([forward[0], forward[1], 0.0]) * 0.05
        rim = [(math.cos(i * math.tau / 24), math.sin(i * math.tau / 24)) for i in range(24)]
        pts = [tuple(centre + np.array([left[0] * x, left[1] * x, y]) * 0.38) for x, y in rim]
        sign_b = Builder(f"SpeedSign{int(sign_s)}", [material(f"Sign60_{int(sign_s)}", "sign_60.png", rough=0.5)])
        sign_b.face(pts[::-1], [(0.5 - x / 2, 0.5 + y / 2) for x, y in rim][::-1])
        sign_b.finish()
    posts.finish()
    trees.finish(smooth=True)
    crowns.finish(smooth=True)

    # --- Table Mountain, Lion's Head and Signal Hill as a far backdrop ---------------------------
    skyline = [(95, 0), (118, 2), (128, 6), (136, 10.5), (142, 8.5), (147, 12.5), (150, 13.3), (178, 13.6),
               (182, 12), (188, 6), (193, 4.5), (199, 9), (204, 14), (209, 9.5), (214, 8), (222, 11), (240, 12),
               (262, 8), (285, 3), (300, 0)]  # (compass bearing in degrees, height above the horizon in degrees)
    hills = Builder("Backdrop", [material("Mountain", "mountain.png", rough=1.0)])
    bearings = np.arange(95.0, 300.5, 1.0)
    heights = np.interp(bearings, [b for b, _ in skyline], [e for _, e in skyline])
    heights = heights + rng.normal(0, 0.12, len(bearings)) * (heights > 1.0)
    rows = [(0.9, -0.01, 1.0), (1.0, 0.5, 0.45), (1.03, 1.0, 0.0)]  # (radius factor, height factor, texture v)
    grid = []
    for bearing, elevation in zip(bearings, heights):
        top = BACKDROP_M * math.tan(math.radians(max(elevation, 0.05)))
        rad = math.radians(bearing)
        u = (bearing - 95.0) / 205.0
        grid.append([((BACKDROP_M * r * math.sin(rad), BACKDROP_M * r * math.cos(rad), top * h), (u, 1.0 - v))
                     for r, h, v in rows])
    for i in range(len(grid) - 1):
        for k in range(len(rows) - 1):
            quad = [grid[i][k], grid[i + 1][k], grid[i + 1][k + 1], grid[i][k + 1]]
            hills.face([q[0] for q in quad], [q[1] for q in quad])
    hills.finish(smooth=True)

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format="GLB", export_apply=True, export_yup=True)
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(json.dumps({"glb": os.path.relpath(OUT_GLB, ROOT), "triangles": tris, "stop_lines_m": stop_s, "buildings_invented": sum(1 for lot in lots if str(lot[1]).startswith("infill")),
                      "buildings": len(footprints), "size_mb": round(os.path.getsize(OUT_GLB) / 1e6, 2)}))


if __name__ == "__main__":
    main()
