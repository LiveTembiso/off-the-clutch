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

import bpy  # isort: skip  (bmesh only exists once bpy is loaded)
import bmesh
import mapbox_earcut as earcut
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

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
END_STOP_BACK_M = 9.0  # stop line before the junction at the far end


def material(name, image=None, color=(0.8, 0.8, 0.8), rough=0.9, emission=None):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    if image:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(os.path.join(TEX, image))
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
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
        self.face(
            [(a[0], a[1], z0), (b[0], b[1], z0), (b[0], b[1], z1), (a[0], a[1], z1)],
            [(u0 / tile_w, z0 / tile_h), ((u0 + length) / tile_w, z0 / tile_h),
             ((u0 + length) / tile_w, z1 / tile_h), (u0 / tile_w, z1 / tile_h)],
            slot,
        )
        return u0 + length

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


def polygons(geom):
    if geom.is_empty:
        return []
    return [g for g in getattr(geom, "geoms", [geom]) if isinstance(g, Polygon) and g.area > 0.5]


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
        width = road["width"] + (0.7 if road["main"] else 0.4)
        road_parts.append(shape.buffer(width / 2, cap_style=2, join_style=1))
    roads = unary_union(road_parts).buffer(1.2).buffer(-1.2).intersection(region)
    paving = region.difference(roads)

    asphalt = material("Asphalt", "asphalt.png", rough=0.92)
    slabs = material("Paving", "paving.png", rough=0.85)
    kerb = material("Kerb", color=(0.62, 0.62, 0.6), rough=0.8)
    white = material("PaintWhite", color=(0.92, 0.92, 0.9), rough=0.6)
    yellow = material("PaintYellow", color=(0.95, 0.72, 0.08), rough=0.6)

    road_b = Builder("Road-col", [asphalt])
    for poly in polygons(roads):
        road_b.flat_polygon(poly, 0.0)
    road_b.finish()

    pave_b = Builder("Pavement-col", [slabs, kerb])
    for poly in polygons(paving):
        pave_b.flat_polygon(poly, KERB_M)
        poly = orient(poly, 1.0)
        for ring in [poly.exterior] + list(poly.interiors):
            pts = list(ring.coords)
            u = 0.0
            for a, b in zip(pts, pts[1:]):
                u = pave_b.wall(a, b, 0.0, KERB_M, 1, u, 1.0, 1.0)
    pave_b.finish()

    # --- road paint (South African: white centre and lane lines, yellow left edge lines) ----
    stops = [s["at"] for s in data["signals"]]
    stop_s = sorted({round(LineString(data["main_line"]).project(Point(p)), 1) for p in stops})
    stop_s = [s for s in stop_s if s > 20.0] + [round(line.length - END_STOP_BACK_M, 1)]
    crossing_s = [s for s in stop_s if s < line.length - 30.0]
    paint = Builder("Markings", [white, yellow])
    half = lane * 2
    gaps = [(s - 7.0, s + 7.0) for s in crossing_s]

    def clear(s0, s1):
        return all(s1 < a or s0 > b for a, b in gaps)

    s = 2.0
    while s < line.length - 2.0:
        if clear(s, s + 3.0):
            for offset in (-lane, lane):
                line.strip(paint, s, s + 3.0, offset, 0.1)
        s += 9.0
    spans, start = [], 0.0
    for a, b in gaps:
        spans.append((start, a))
        start = b
    spans.append((start, line.length))
    for a, b in spans:
        for offset in (-0.1, 0.1):
            line.strip(paint, a, b, offset, 0.1)
        for offset in (-half + 0.15, half - 0.15):
            line.strip(paint, a, b, offset, 0.1, slot=1)
    for s in crossing_s:  # signalled pedestrian crossing: two lines across, stop lines before it
        for ds in (-2.0, 2.0):
            line.strip(paint, s + ds - 0.15, s + ds + 0.15, 0.0, half * 2 - 0.6)
        line.strip(paint, s - 4.2, s - 3.8, half / 2, half - 0.3)
        line.strip(paint, s + 3.8, s + 4.2, -half / 2, half - 0.3)
    end = line.length - END_STOP_BACK_M
    line.strip(paint, end - 0.2, end + 0.2, half / 2, half - 0.3)
    paint.finish()

    # --- buildings --------------------------------------------------------------------------
    facades = [material(f"Facade{n.title()}", f"facade_{n}.png", rough=0.8) for n in ("cream", "white", "ochre", "grey")]
    roof = material("Roof", "roof.png", rough=0.95)
    build = Builder("Buildings-col", facades + [roof])
    keep_clear = roads.buffer(1.5)
    footprints = []
    for b in data["buildings"]:
        if len(b["ring"]) < 3:
            continue
        shape = Polygon(b["ring"]).buffer(0)
        if shape.is_empty or not shape.intersects(region):
            continue
        for poly in polygons(shape.difference(keep_clear)):
            poly = orient(poly.simplify(0.15), 1.0)
            if poly.area < 12.0:
                continue
            floors = b["levels"] or pick(b["id"], [2, 2, 2, 3, 3, 4, 5])
            height = floors * FLOOR_M + 0.6
            slot = pick(str(b["id"]) + "w", [0, 1, 2, 3])
            footprints.append(poly)
            for ring in [poly.exterior] + list(poly.interiors):
                pts = list(ring.coords)
                u = 0.0
                for a, c in zip(pts, pts[1:]):
                    u = build.wall(a, c, KERB_M, KERB_M + height, slot, u, FACADE_W, FACADE_H)
            build.flat_polygon(poly, KERB_M + height, slot=4, tile=8.0)
    build.finish()
    built = unary_union(footprints).buffer(1.0)

    # --- street lights and trees along the main road ---------------------------------------
    metal = material("LampPost", color=(0.25, 0.27, 0.29), rough=0.5)
    lamp = material("LampHead", color=(0.9, 0.9, 0.85), rough=0.4)
    trunk = material("TreeTrunk", color=(0.3, 0.22, 0.15), rough=0.95)
    leaves = material("TreeLeaves", color=(0.09, 0.2, 0.07), rough=0.95)
    posts = Builder("StreetLights", [metal, lamp])
    trees = Builder("Trees", [trunk, leaves])
    free = paving.difference(built)
    s = 12.0
    count = 0
    while s < line.length - 6.0:
        for side in (1, -1):
            at = line.at(s, side * (half + 1.3))
            if free.contains(Point(at)) and all(abs(s - c) > 6.0 for c in stop_s):
                inward = np.array(line.at(s, side * (half - 1.2))) - np.array(at)
                inward /= np.linalg.norm(inward)
                posts.tube((at[0], at[1], KERB_M), 0.09, 8.0, 0, top_radius=0.06)
                tip = (at[0] + inward[0] * 1.6, at[1] + inward[1] * 1.6)
                posts.box(((at[0] + tip[0]) / 2, (at[1] + tip[1]) / 2, KERB_M + 8.0),
                          (abs(inward[0]) * 1.6 + 0.08, abs(inward[1]) * 1.6 + 0.08, 0.08), 0)
                posts.box((tip[0], tip[1], KERB_M + 7.95), (0.5, 0.5, 0.12), 1)
            tree_at = line.at(s + 14.0, side * (half + 2.6))
            if free.contains(Point(tree_at).buffer(1.6)):
                size = pick((count, side), [0.85, 1.0, 1.15])
                trees.tube((tree_at[0], tree_at[1], KERB_M), 0.16 * size, 2.6 * size, 0, sides=7, top_radius=0.11 * size)
                for dx, dy, dz, radius in ((0.0, 0.0, 4.3, 1.9), (0.9, 0.3, 3.6, 1.3), (-0.8, -0.5, 3.8, 1.4),
                                           (0.2, -0.9, 4.9, 1.2), (-0.3, 0.8, 5.0, 1.1)):
                    trees.blob((tree_at[0] + dx * size, tree_at[1] + dy * size, KERB_M + dz * size), radius * size, 1,
                               seed=count * 7 + int(dz * 10))
                count += 1
        s += 28.0
    posts.finish()
    trees.finish(smooth=True)

    os.makedirs(os.path.dirname(OUT_GLB), exist_ok=True)
    os.makedirs(os.path.dirname(OUT_BLEND), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    bpy.ops.export_scene.gltf(filepath=OUT_GLB, export_format="GLB", export_apply=True, export_yup=True)
    tris = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
    print(json.dumps({"glb": os.path.relpath(OUT_GLB, ROOT), "triangles": tris, "stop_lines_m": stop_s,
                      "buildings": len(footprints), "size_mb": round(os.path.getsize(OUT_GLB) / 1e6, 2)}))


if __name__ == "__main__":
    main()
