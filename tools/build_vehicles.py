#!/usr/bin/env python3
"""Build every vehicle model from its VehicleSpec.

    python3 tools/build_vehicles.py [name ...]     (needs: pip install bpy opencv-python)

Reads   vehicles/<name>/<name>_spec.tres       the only source of overall dimensions
Writes  vehicles/<name>/<name>.glb             (and hatchback_traffic.glb, a lighter copy for traffic)
        source_assets/blender/<name>.blend

Proportions first: every model is laid out in metres measured back from the nose of its real reference
vehicle (docs/vehicle_proportions.md). Detail is deliberately simple.

Blender frame: nose towards +Y, the vehicle's right side is +X (the driver's side), z up.
Exported to glTF that becomes the game's frame: nose towards -Z, right is +X, y up.
"""
import math
import os
import re
import sys

import bpy  # isort: skip  (bmesh and mathutils only exist once bpy is loaded)
import bmesh
import cv2
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEX = os.path.join(ROOT, "source_assets", "textures")
PLATE = "OFF CLU WP"


def read_spec(name):
    text = open(os.path.join(ROOT, "vehicles", name, name + "_spec.tres")).read()
    return {k: float(v) for k, v in re.findall(r"^(\w+_m) = ([\d.]+)$", text, re.M)}


def material(name, color, rough=0.5, metallic=0.0, emission=None, image=None, alpha=1.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    mat.use_backface_culling = name in ("Paint", "Glass", "Interior")  # the shell is one-sided; thin panels are not
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:  # see-through: exported as a blended material
        bsdf.inputs["Alpha"].default_value = alpha
        for attr, value in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            if hasattr(mat, attr):
                try:
                    setattr(mat, attr, value)
                except (TypeError, AttributeError):
                    pass
    if image:
        tex = mat.node_tree.nodes.new("ShaderNodeTexImage")
        tex.image = bpy.data.images.load(image)
        mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = 1.0
    return mat


def plate_image():
    os.makedirs(TEX, exist_ok=True)
    path = os.path.join(TEX, "plate_western_cape.png")
    img = np.full((128, 512, 3), 245, np.uint8)
    cv2.rectangle(img, (4, 4), (507, 123), (30, 30, 30), 4, cv2.LINE_AA)
    size = cv2.getTextSize(PLATE, cv2.FONT_HERSHEY_DUPLEX, 2.6, 6)[0]
    cv2.putText(img, PLATE, ((512 - size[0]) // 2, (128 + size[1]) // 2), cv2.FONT_HERSHEY_DUPLEX, 2.6,
                (20, 20, 20), 6, cv2.LINE_AA)
    cv2.imwrite(path, img)
    return path


def learner_image():
    path = os.path.join(TEX, "learner_plate.png")
    img = np.full((256, 256, 3), 250, np.uint8)
    cv2.rectangle(img, (3, 3), (252, 252), (200, 200, 200), 3)
    cv2.putText(img, "L", (62, 205), cv2.FONT_HERSHEY_DUPLEX, 6.4, (30, 30, 215), 26, cv2.LINE_AA)
    cv2.imwrite(path, img)
    return path


def link(name, bm, materials, smooth_angle=None):
    mesh = bpy.data.meshes.new(name)
    if smooth_angle is not None:
        limit = math.radians(smooth_angle)
        for face in bm.faces:
            face.smooth = True
        for edge in bm.edges:
            edge.smooth = len(edge.link_faces) == 2 and edge.calc_face_angle(0.0) < limit
    bm.to_mesh(mesh)
    bm.free()
    for mat in materials:
        mesh.materials.append(mat)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    return obj


# --- the three cars that share one body cage --------------------------------------------------------
# stations: (metres back from the nose, top, belt line, width factor, floor lift), tail first.
# side_glass / pillars / screens name the gaps between stations (gap i lies between station i and i + 1).
CARS = {
    "hatchback": {  # VW Polo Vivo
        "paint": (0.8, 0.2, 0.03), "reference": (3.972, 1.462), "roof_w": 0.70,
        "stations": [
            (3.972, 0.96, 0.87, 0.88, 0.15),  # 0 tail face
            (3.945, 1.04, 0.91, 0.955, 0.04),
            (3.90, 1.10, 0.955, 0.98, 0.0),  # 2 bottom of the back window
            (3.72, 1.335, 0.99, 0.995, 0.0),
            (3.62, 1.40, 0.985, 1.0, 0.0),  # 4 back edge of the roof, back of the quarter glass
            (3.42, 1.435, 0.965, 1.0, 0.0),  # 5 front of the quarter glass
            (3.36, 1.44, 0.962, 1.0, 0.0),  # 6 back of the rear door glass
            (2.80, 1.462, 0.938, 1.0, 0.0),  # 7 front of the rear door glass
            (2.72, 1.462, 0.935, 1.0, 0.0),  # 8 front of the B pillar
            (2.01, 1.452, 0.918, 1.0, 0.0),  # 9 front edge of the roof
            (1.93, 1.425, 0.915, 1.0, 0.0),  # 10 top of the windscreen
            (1.24, 0.995, 0.905, 1.0, 0.0),  # 11 bottom of the windscreen
            (1.17, 0.965, 0.895, 1.0, 0.0),  # 12 back edge of the bonnet
            (0.40, 0.875, 0.81, 0.985, 0.0),
            (0.11, 0.81, 0.75, 0.95, 0.02),  # 14 front edge of the bonnet
            (0.03, 0.75, 0.68, 0.905, 0.05),
            (0.0, 0.67, 0.61, 0.84, 0.15),  # 16 nose face
        ],
        "side_glass": (4, 6, 8, 9, 10), "pillars": (5, 7), "screens": (2, 3, 10),
        "doors": [(1.30, 2.76, "both"), (2.76, 3.38, "both")], "belt": 0.93,
        "mirror": (1.42, 0.985), "learner": True,
        "rows": [("pair", 2.14), ("bench", 2.92)], "seat_x": 0.36, "cushion": 0.41, "console": True,
        "dash": (1.54, 0.84, (1.36, 0.46, 0.26)), "steering": (0.36, 1.80, 0.97, -68),
    },
    "sedan": {  # Toyota Corolla Quest
        "paint": (0.02, 0.33, 0.36), "reference": (4.62, 1.465), "roof_w": 0.70,
        "stations": [
            (4.62, 0.93, 0.86, 0.86, 0.16),  # 0 tail face
            (4.59, 1.00, 0.90, 0.95, 0.04),
            (4.50, 1.04, 0.93, 0.98, 0.0),  # 2 back edge of the boot lid
            (4.05, 1.07, 0.955, 1.0, 0.0),  # 3 bottom of the back window
            (3.72, 1.33, 0.965, 1.0, 0.0),
            (3.55, 1.415, 0.962, 1.0, 0.0),  # 5 back edge of the roof
            (3.38, 1.445, 0.955, 1.0, 0.0),  # 6 back of the rear door glass
            (2.70, 1.465, 0.94, 1.0, 0.0),  # 7 front of the rear door glass
            (2.62, 1.465, 0.938, 1.0, 0.0),  # 8 front of the B pillar
            (2.16, 1.455, 0.925, 1.0, 0.0),  # 9 front edge of the roof
            (2.08, 1.425, 0.922, 1.0, 0.0),  # 10 top of the windscreen
            (1.38, 1.00, 0.91, 1.0, 0.0),  # 11 bottom of the windscreen
            (1.31, 0.97, 0.90, 1.0, 0.0),
            (0.45, 0.88, 0.81, 0.985, 0.0),
            (0.12, 0.80, 0.74, 0.95, 0.02),
            (0.03, 0.74, 0.67, 0.905, 0.05),
            (0.0, 0.66, 0.60, 0.84, 0.15),  # 16 nose face
        ],
        "side_glass": (6, 8, 9, 10), "pillars": (7,), "screens": (3, 4, 10),
        "doors": [(1.47, 2.66, "both"), (2.66, 3.42, "both")], "belt": 0.93, "dzr": -0.07,
        "mirror": (1.58, 0.99),
        "rows": [("pair", 2.37), ("bench", 3.22)], "seat_x": 0.37, "cushion": 0.40, "console": True,
        "dash": (1.68, 0.84, (1.44, 0.46, 0.26)), "steering": (0.37, 1.98, 0.97, -68),
    },
    "minibus_taxi": {  # Toyota HiAce Ses'fikile 16-seater, laid out from Toyota's photographs of it
        "paint": (0.9, 0.9, 0.88), "reference": (5.38, 2.285), "roof_w": 0.86,
        "stations": [
            (5.38, 1.00, 0.90, 0.90, 0.20),  # 0 tail face
            (5.36, 1.20, 1.05, 0.96, 0.05),
            (5.33, 1.44, 1.38, 0.985, 0.0),  # 2 bottom of the back window
            (5.27, 1.95, 1.38, 0.995, 0.0),  # 3 top of the back window; the high roof rises above it
            (5.17, 2.275, 1.38, 1.0, 0.0),
            (5.02, 2.285, 1.38, 1.0, 0.0),  # 5 back of the last side window
            (4.12, 2.285, 1.38, 1.0, 0.0),
            (4.04, 2.285, 1.38, 1.0, 0.0),
            (3.10, 2.285, 1.38, 1.0, 0.0),
            (3.02, 2.285, 1.38, 1.0, 0.0),
            (2.06, 2.285, 1.38, 1.0, 0.0),  # 10 front of the sliding door window
            (1.96, 2.285, 1.38, 1.0, 0.0),  # 11 front of the B pillar
            (1.60, 2.275, 1.38, 1.0, 0.0),  # 12 the high roof reaches full height
            (0.92, 1.95, 1.37, 1.0, 0.0),  # 13 top of the windscreen
            (0.42, 1.36, 1.30, 1.0, 0.0),  # 14 bottom of the windscreen
            (0.36, 1.33, 1.27, 1.0, 0.0),
            (0.09, 1.02, 0.96, 0.975, 0.0),  # 16 top of the headlamps
            (0.035, 0.94, 0.86, 0.95, 0.03),
            (0.0, 0.80, 0.70, 0.90, 0.16),  # 18 nose face: upright, with a deep black bumper
        ],
        "side_glass": (5, 7, 9, 11, 12, 13), "pillars": (6, 8, 10), "screens": (2, 13),
        "doors": [(0.50, 1.55, "both"), (1.96, 3.10, "left")], "belt": 1.36, "glass_top": 1.93,
        "dzf": 0.26, "dzr": 0.25, "dzp": 0.04, "bumper_top": 0.74, "taxi_livery": True,
        "mirror": (0.75, 1.50), "mirror_black": True,
        "rows": [("pair", 1.30), ("bench", 2.25), ("bench", 3.05), ("bench", 3.85), ("bench", 4.70)],
        "seat_x": 0.5, "cushion": 1.0, "console": False,
        "dash": (0.72, 1.20, (1.6, 0.4, 0.28)), "steering": (0.5, 0.98, 1.42, -50),
    },
}


def body_cage(spec, design):
    """Quad cage for a car body: one ring of points per station, tail to nose.

    Points and stations are doubled up a few centimetres apart wherever the real car has a crisp edge
    (sill, shoulder, roof rail, bumper faces, roof ends, cowl), so the smoothed surface keeps flat panels
    and tight corners instead of turning into a bubble.
    """
    length, half_w, top = spec["length_m"], spec["width_m"] / 2, spec["height_m"]
    floor = spec["ground_clearance_m"]
    roof_w = half_w * design["roof_w"]
    reference_length, reference_height = design["reference"]
    scale_y, scale_z = length / reference_length, top / reference_height
    stations = [(reference_length / 2 - s[0],) + tuple(s[1:]) for s in design["stations"]]
    glass_top = design.get("glass_top", 99.0) * scale_z  # side glass stops here on a high-roof body
    bm = bmesh.new()
    rings = []
    for y, z_top, z_belt, w, lift in stations:
        z_top, z_belt, hw, zf = z_top * scale_z, z_belt * scale_z, w * half_w, floor + lift
        cabin = max(0.0, min(1.0, (z_top - z_belt - 0.1) / 0.3))
        low = [  # the same on every station: floor, sill, door, shoulder
            (0.0, zf), (hw * 0.86, zf), (hw * 0.965, zf + 0.03), (hw * 0.992, zf + 0.14),
            (hw, zf + 0.34), (hw, z_belt - 0.2), (hw * 0.994, z_belt - 0.05), (hw * 0.968, z_belt),
        ]
        bonnet = [(hw * 0.95, z_top - 0.035), (hw * 0.9, z_top - 0.018), (hw * 0.8, z_top - 0.006),
                  (hw * 0.42, z_top), (0.0, z_top + 0.006)]
        house = [(hw * 0.95, z_belt + 0.018), (roof_w + 0.035, min(z_top - 0.1, glass_top)), (roof_w, z_top - 0.045),
                 (roof_w * 0.6, z_top - 0.004), (0.0, z_top)]
        high = [(a[0] + (c[0] - a[0]) * cabin, a[1] + (c[1] - a[1]) * cabin) for a, c in zip(bonnet, house)]
        half = low + high
        loop = half + [(-x, z) for x, z in reversed(half[1:-1])]
        rings.append([bm.verts.new((x, y * scale_y, z)) for x, z in loop])
    count = len(rings[0])
    faces = {}
    for i in range(len(rings) - 1):
        for j in range(count):
            a, b = rings[i][j], rings[i][(j + 1) % count]
            c, d = rings[i + 1][(j + 1) % count], rings[i + 1][j]
            faces[(i, j)] = bm.faces.new((d, c, b, a))
    for ring, flip in ((rings[0], False), (rings[-1], True)):
        centre = sum((v.co for v in ring), Vector()) / count
        push = Vector((0, 0.012 if flip else -0.012, 0))
        inner = [bm.verts.new(centre + (v.co - centre) * 0.8 + push) for v in ring]
        for j in range(count):
            quad = (ring[j], ring[(j + 1) % count], inner[(j + 1) % count], inner[j])
            bm.faces.new(quad if flip else quad[::-1])
        bm.faces.new(inner if flip else inner[::-1])

    def paint_slot(i, j, slot):
        for column in (j, count - 2 - j):
            if (i, column) in faces:
                faces[(i, column)].material_index = slot

    last = len(rings) - 2
    for i in range(len(rings) - 1):  # black sills, and deeper black on the bumper bottoms
        for j in ((1, 2) if i in (0, 1, last - 1, last) else (2,)):
            paint_slot(i, j, 2)
    for i in design["side_glass"]:  # the belt-to-rail band
        paint_slot(i, 8, 1)
    for i in design["pillars"]:
        paint_slot(i, 8, 2)
    for i in design["screens"]:  # back window and windscreen: the top bands on the sloping gaps
        for j in (10, 11):
            paint_slot(i, j, 1)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    crease = bm.edges.layers.float.new("crease_edge")
    for i in range(len(rings) - 1):
        for j, amount in ((3, 0.5), (7, 0.6), (8, 0.4), (10, 0.45)):
            for column in (j, count - j):
                edge = bm.edges.get((rings[i][column % count], rings[i + 1][column % count]))
                if edge is not None:
                    edge[crease] = amount
    bm.normal_update()
    return bm


def wheel(name, radius, side, materials, width=0.195):
    """Tyre and alloy rim, turned about the x axis. side is +1 for the right, -1 for the left."""
    rim_r = radius * 0.67
    profile = [  # (x outward, r, material slot)
        (-width / 2, rim_r, 0), (-width / 2, radius - 0.03, 0), (-width * 0.38, radius, 0),
        (width * 0.38, radius, 0), (width / 2, radius - 0.03, 0), (width / 2, rim_r, 0),
        (width * 0.42, rim_r - 0.01, 1), (width * 0.30, rim_r - 0.03, 1), (width * 0.30, 0.06, 1),
        (width * 0.36, 0.05, 1), (width * 0.36, 0.0, 1),
    ]
    seg = 32
    bm = bmesh.new()
    rows = []
    for x, r, _ in profile:
        if r == 0.0:
            rows.append([bm.verts.new((x * side, 0, 0))])
        else:
            rows.append([bm.verts.new((x * side, r * math.cos(k * math.tau / seg), r * math.sin(k * math.tau / seg)))
                         for k in range(seg)])
    for i in range(len(rows) - 1):
        slot = profile[i + 1][2]
        for k in range(seg):
            if len(rows[i + 1]) == 1:
                verts = (rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][0])
            else:
                verts = (rows[i][k], rows[i][(k + 1) % seg], rows[i + 1][(k + 1) % seg], rows[i + 1][k])
            face = bm.faces.new(verts if side > 0 else verts[::-1])
            face.material_index = slot
    inner = bm.faces.new(rows[0][::-1] if side > 0 else rows[0])
    inner.material_index = 2
    x_face = width * 0.30 * side + 0.004 * side
    for spoke in range(5):  # dark openings between five spokes
        a0 = spoke * math.tau / 5 + 0.22
        a1 = (spoke + 1) * math.tau / 5 - 0.22
        pts = []
        for r in (0.085, rim_r - 0.045):
            for a in np.linspace(a0, a1, 5):
                pts.append((x_face, r * math.cos(a), r * math.sin(a)))
        grid = [bm.verts.new(p) for p in pts]
        for k in range(4):
            verts = (grid[k], grid[k + 1], grid[k + 6], grid[k + 5])
            face = bm.faces.new(verts if side < 0 else verts[::-1])
            face.material_index = 2
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces if f.material_index != 2])
    return link(name, bm, materials, smooth_angle=35)


class Patches:
    """Thin panels laid onto the body by casting rays at it, so lamps and trim follow its curves."""

    def __init__(self, body_obj):
        bm = bmesh.new()
        bm.from_mesh(body_obj.data)
        self.tree = BVHTree.FromBMesh(bm)
        bm.free()
        self.parts = {}

    def add(self, name, mat, face, a0, a1, z0, z1, cell=0.02, lift=0.006, round_r=0.0, mirror=False, uv=False):
        """face: 'front', 'rear', 'right' or 'left'. a is x for front/rear panels and y for side panels."""
        origin, direction = {
            "front": (lambda a, z: Vector((a, 20, z)), Vector((0, -1, 0))),
            "rear": (lambda a, z: Vector((a, -20, z)), Vector((0, 1, 0))),
            "right": (lambda a, z: Vector((5, a, z)), Vector((-1, 0, 0))),
            "left": (lambda a, z: Vector((-5, a, z)), Vector((1, 0, 0))),
        }[face]
        bm, materials = self.parts.setdefault(name, (bmesh.new(), [mat]))
        layer = bm.loops.layers.uv.verify()
        na, nz = max(1, round((a1 - a0) / cell)), max(1, round((z1 - z0) / cell))
        grid = {}
        for i in range(na + 1):
            for k in range(nz + 1):
                a, z = a0 + (a1 - a0) * i / na, z0 + (z1 - z0) * k / nz
                if round_r:  # pull the corners in to round them
                    ca = min(max(a, a0 + round_r), a1 - round_r)
                    cz = min(max(z, z0 + round_r), z1 - round_r)
                    d = math.hypot(a - ca, z - cz)
                    if d > round_r:
                        a, z = ca + (a - ca) * round_r / d, cz + (z - cz) * round_r / d
                hit, normal, _, _ = self.tree.ray_cast(origin(a, z), direction)
                if hit is None:
                    continue
                grid[(i, k)] = (bm.verts.new(hit - direction * lift), (i / na, k / nz))
        flip = face in ("front", "left")
        for i in range(na):
            for k in range(nz):
                keys = [(i, k), (i + 1, k), (i + 1, k + 1), (i, k + 1)]
                if not all(key in grid for key in keys):
                    continue
                order = keys[::-1] if flip else keys
                quad = bm.faces.new([grid[key][0] for key in order])
                for loop, key in zip(quad.loops, order):
                    u, v = grid[key][1]
                    loop[layer].uv = ((1 - u) if face in ("front", "left") else u, v) if uv else (u, v)
        if mirror:
            self.add(name, mat, face, -a1, -a0, z0, z1, cell, lift, round_r, False, uv)

    def finish(self):
        return [link(name, bm, mats, smooth_angle=60) for name, (bm, mats) in self.parts.items()]



def materials(paint_rgb):
    m = {
        "paint": material("Paint", paint_rgb, rough=0.35, metallic=0.1),
        "glass": material("Glass", (0.1, 0.14, 0.16), rough=0.04, metallic=0.2, alpha=0.42),
        "dark_glass": material("GlassDark", (0.03, 0.045, 0.055), rough=0.05, metallic=0.4),
        "cabin": material("Interior", (0.055, 0.055, 0.06), rough=0.9),
        "seat": material("SeatCloth", (0.13, 0.13, 0.15), rough=0.95),
        "black": material("TrimBlack", (0.02, 0.02, 0.022), rough=0.55),
        "tyre": material("Tyre", (0.025, 0.025, 0.027), rough=0.9),
        "rim": material("Rim", (0.72, 0.73, 0.75), rough=0.3, metallic=0.9),
        "plate": material("Plate", (1, 1, 1), rough=0.5, image=plate_image()),
        "housing": material("LampHousing", (0.015, 0.015, 0.017), rough=0.35),
        # the mirror glass: a bright, almost perfectly smooth metal, so it reflects the sky and the street
        "mirror": material("MirrorGlass", (0.9, 0.92, 0.94), rough=0.03, metallic=1.0),
        "LampHead": material("LampHead", (0.92, 0.94, 0.96), 0.15, emission=(1.0, 0.97, 0.9)),
        "LampDaytime": material("LampDaytime", (0.95, 0.95, 0.97), 0.2, emission=(1, 1, 1)),
        "LampIndicatorLeft": material("LampIndicatorLeft", (0.95, 0.5, 0.05), 0.25, emission=(1.0, 0.45, 0.0)),
        "LampIndicatorRight": material("LampIndicatorRight", (0.95, 0.5, 0.05), 0.25, emission=(1.0, 0.45, 0.0)),
        "LampTail": material("LampTail", (0.55, 0.02, 0.02), 0.25, emission=(1.0, 0.03, 0.02)),
        "LampBrake": material("LampBrake", (0.7, 0.03, 0.03), 0.2, emission=(1.0, 0.05, 0.03)),
        "LampReverse": material("LampReverse", (0.93, 0.93, 0.95), 0.2, emission=(1, 1, 1)),
        "LampPlate": material("LampPlate", (0.9, 0.9, 0.9), 0.3, emission=(1, 1, 0.95)),
    }
    return m


def block(bm, centre, size, slot=0, taper=1.0):
    made = bmesh.ops.create_cube(bm, size=1.0)
    for v in made["verts"]:
        squeeze = taper if v.co.z > 0 else 1.0
        v.co = Vector((centre[0] + v.co.x * size[0] * squeeze, centre[1] + v.co.y * size[1],
                       centre[2] + v.co.z * size[2]))
    for f in {f for v in made["verts"] for f in v.link_faces}:
        f.material_index = slot


def beam(bm, start, end, thick, slot=0, wide=None):
    """A bar from one point to another: `thick` deep and `wide` across (square if wide is not given)."""
    start, end = Vector(start), Vector(end)
    turn = (end - start).to_track_quat("Y", "Z").to_matrix()
    made = bmesh.ops.create_cube(bm, size=1.0)
    for v in made["verts"]:
        v.co = (start + end) / 2 + turn @ Vector((v.co.x * (wide or thick), v.co.y * (end - start).length, v.co.z * thick))
    for f in {f for v in made["verts"] for f in v.link_faces}:
        f.material_index = slot


def cut_arches(body, axles_y, x_centre, radius, black, depth=0.52):
    for y in axles_y:
        for side in (1, -1):
            bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius + 0.065, depth=depth,
                                                rotation=(0, math.pi / 2, 0),
                                                location=(side * x_centre, y, radius - 0.01))
            cutter = bpy.context.active_object
            for _ in range(3):
                cutter.data.materials.append(black)
            for poly in cutter.data.polygons:
                poly.material_index = 2
            cut = body.modifiers.new("Arch", "BOOLEAN")
            cut.object, cut.operation, cut.solver = cutter, "DIFFERENCE", "EXACT"
            cut.material_mode = "TRANSFER"
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.modifier_apply(modifier=cut.name)
            bpy.data.objects.remove(cutter, do_unlink=True)


def lay_lamps(p, m, hw, design, fog_z=None, high_brake_z=None, rear=True):
    """Lamps and plates in their legal places: indicators outermost, brake and tail at the back."""
    f, r = design.get("dzf", 0.0), design.get("dzr", 0.0)
    plate_f = design.get("dzp", f)
    housing = m["housing"]
    p.add("LampHousing", housing, "front", hw * 0.4, hw * 0.93, 0.53 + f, 0.72 + f, round_r=0.035, lift=0.003,
          mirror=True)
    p.add("LampHead", m["LampHead"], "front", hw * 0.44, hw * 0.74, 0.585 + f, 0.70 + f, round_r=0.03, mirror=True)
    p.add("LampIndicatorRight", m["LampIndicatorRight"], "front", hw * 0.755, hw * 0.90, 0.60 + f, 0.70 + f,
          round_r=0.025)
    p.add("LampIndicatorLeft", m["LampIndicatorLeft"], "front", -hw * 0.90, -hw * 0.755, 0.60 + f, 0.70 + f,
          round_r=0.025)
    p.add("LampDaytime", m["LampDaytime"], "front", hw * 0.46, hw * 0.86, 0.545 + f, 0.57 + f, cell=0.012,
          mirror=True)
    p.add("Trim", m["black"], "front", -hw * 0.40, hw * 0.40, 0.60 + f, 0.69 + f, round_r=0.02)
    if fog_z is not None:
        p.add("LampDaytime", m["LampDaytime"], "front", hw * 0.6, hw * 0.74, fog_z, fog_z + 0.06, round_r=0.02,
              mirror=True, lift=0.008)
    p.add("Plates", m["plate"], "front", -0.26, 0.26, 0.42 + plate_f, 0.53 + plate_f, uv=True, lift=0.008)
    if not rear:
        return
    p.add("LampHousing", housing, "rear", hw * 0.4, hw * 0.96, 0.822 + r, 1.018 + r, round_r=0.03, lift=0.003,
          mirror=True)
    p.add("LampIndicatorRight", m["LampIndicatorRight"], "rear", hw * 0.78, hw * 0.93, 0.84 + r, 1.00 + r,
          round_r=0.025)
    p.add("LampIndicatorLeft", m["LampIndicatorLeft"], "rear", -hw * 0.93, -hw * 0.78, 0.84 + r, 1.00 + r,
          round_r=0.025)
    p.add("LampTail", m["LampTail"], "rear", hw * 0.56, hw * 0.77, 0.925 + r, 1.00 + r, mirror=True)
    p.add("LampBrake", m["LampBrake"], "rear", hw * 0.56, hw * 0.77, 0.84 + r, 0.915 + r, mirror=True)
    p.add("LampReverse", m["LampReverse"], "rear", hw * 0.43, hw * 0.55, 0.84 + r, 0.915 + r, mirror=True)
    if high_brake_z is not None:
        p.add("LampBrake", m["LampBrake"], "rear", -0.17, 0.17, high_brake_z, high_brake_z + 0.025, cell=0.0125)
    p.add("Plates", m["plate"], "rear", -0.26, 0.26, 0.60 + r, 0.71 + r, uv=True, lift=0.008)
    p.add("LampPlate", m["LampPlate"], "rear", -0.2, 0.2, 0.72 + r, 0.735 + r, cell=0.0075, lift=0.01)


def lay_ribbon(p, name, mat, face, nose_y, path, width, lift):
    """A strip of constant width laid on a side of the body along a path of (metres from the nose, height)."""
    sign = 1 if face == "right" else -1
    bm, _ = p.parts.setdefault(name, (bmesh.new(), [mat]))
    bm.loops.layers.uv.verify()
    pairs = []
    for i, (d, z) in enumerate(path):
        before, after = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        along = Vector((after[0] - before[0], after[1] - before[1])).normalized()
        pair = []
        for offset in (width / 2, -width / 2):
            hit, _, _, _ = p.tree.ray_cast(Vector((sign * 5, nose_y - (d - along.y * offset), z + along.x * offset)),
                                           Vector((-sign, 0, 0)))
            pair.append(None if hit is None else bm.verts.new(hit + Vector((sign * lift, 0, 0))))
        pairs.append(pair)
    for one, two in zip(pairs, pairs[1:]):
        if None not in one and None not in two:
            bm.faces.new((one[0], two[0], two[1], one[1]))


def lay_door(p, handles, m, face, nose_y, front, back, sill, belt, arches):
    """One door: a thin shut line all the way round (following a wheel arch where it meets one), a recessed
    grip and a handle. front and back are metres from the nose; arches are (axle, radius, centre height)."""
    sign = 1 if face == "right" else -1
    line = 0.008

    def bottom(d):
        z = sill
        for axle, r, cz in arches:
            if abs(d - axle) < r:
                z = max(z, cz + math.sqrt(r * r - (d - axle) ** 2))
        return z

    path = []  # (metres from the nose, height): down the front edge, along the bottom, up the back edge
    z_front, z_back = bottom(front), bottom(back)
    for k in range(13):
        path.append((front, belt + (z_front - belt) * k / 12))
    steps = max(2, round((back - front) / 0.02))
    for k in range(1, steps):
        d = front + (back - front) * k / steps
        path.append((d, bottom(d)))
    for k in range(13):
        path.append((back, z_back + (belt - z_back) * k / 12))
    lay_ribbon(p, "Trim", m["black"], face, nose_y, path, line, 0.003)
    # handle near the back edge of the door, just under the glass
    z = belt - 0.12
    y0, y1 = nose_y - back + 0.06, nose_y - back + 0.21
    p.add("Trim", m["black"], face, y0 - 0.012, y1 + 0.012, z - 0.032, z + 0.03, cell=0.02, lift=0.004,
          round_r=0.022)
    hit, _, _, _ = p.tree.ray_cast(Vector((sign * 5, (y0 + y1) / 2, z)), Vector((-sign, 0, 0)))
    if hit is not None:
        block(handles, (hit.x + sign * 0.011, (y0 + y1) / 2, z + 0.006), (0.016, y1 - y0, 0.026))
        block(handles, (hit.x + sign * 0.004, y0 + 0.012, z + 0.006), (0.014, 0.02, 0.02))
        block(handles, (hit.x + sign * 0.004, y1 - 0.012, z + 0.006), (0.014, 0.02, 0.02))


def make_mirrors(m, hw, nose_y, d, z, scale=1.0, black=False):
    """Door mirrors: a body-colour shell on a short black arm, with mirror glass on the face the driver
    looks at (the back)."""
    shell, glass, arms = bmesh.new(), bmesh.new(), bmesh.new()
    for sign in (1, -1):
        cx, cy = sign * (hw + 0.115 * scale), nose_y - d
        made = bmesh.ops.create_uvsphere(shell, u_segments=16, v_segments=10, radius=0.5)
        for v in made["verts"]:
            back = max(v.co.y, -0.16)  # flat back for the glass
            x, up = (math.copysign(abs(2 * c) ** 0.6, c) / 2 for c in (v.co.x, v.co.z))  # squarer than a ball
            v.co = Vector((cx + x * 0.2 * scale, cy + back * 0.15 * scale, z + up * 0.135 * scale))
        made = bmesh.ops.create_circle(glass, cap_ends=True, segments=24, radius=1.0)
        for v in made["verts"]:
            v.co = Vector((cx + v.co.x * 0.082 * scale, cy - (0.16 * 0.15 + 0.004) * scale,
                           z + v.co.y * 0.052 * scale))
        block(arms, (sign * (hw + 0.01), cy + 0.01, z - 0.035 * scale), (0.12 * scale, 0.05 * scale, 0.03 * scale))
    bmesh.ops.recalc_face_normals(shell, faces=shell.faces[:])
    link("Mirrors", shell, [m["black"] if black else m["paint"]], smooth_angle=60)
    link("MirrorGlass", glass, [m["mirror"]])
    link("MirrorArms", arms, [m["black"]])


def make_wheels(m, radius, track, axles_y, width=0.195, dual_rear=False, half_width=None):
    names = [("WheelFL", -1, 0), ("WheelFR", 1, 0), ("WheelRL", -1, 1), ("WheelRR", 1, 1)]
    for name, side, axle in names:
        mats = [m["tyre"], m["rim"], m["black"]]
        if axle == 1 and dual_rear:
            centre = min(track / 2, half_width - width - 0.04)
            for suffix, offset in (("", width / 2 + 0.015), ("Inner", -width / 2 - 0.015)):
                obj = wheel(name + suffix, radius, side, mats, width)
                obj.location = (side * (centre + offset), axles_y[axle], radius)
        else:
            obj = wheel(name, radius, side, mats, width)
            obj.location = (side * track / 2, axles_y[axle], radius)


def split_body(body, m):
    """Move the glass and the black trim of the body into their own objects."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    for slot, name in ((1, "Glass"), (2, "Arches")):
        chosen = [f for f in bm.faces if f.material_index == slot]
        if not chosen:
            continue
        geom = bmesh.ops.split(bm, geom=chosen)["geom"]
        part = bmesh.new()
        table = {}
        for face in [g for g in geom if isinstance(g, bmesh.types.BMFace)]:
            part.faces.new([table.setdefault(v.index, part.verts.new(v.co)) for v in face.verts])
        link(name, part, [m["glass"] if slot == 1 else m["black"]], smooth_angle=40)
        bmesh.ops.delete(bm, geom=[g for g in geom if isinstance(g, bmesh.types.BMFace)], context="FACES")
    shell = link("BodyShell", bm, [m["paint"]], smooth_angle=40)
    bpy.data.objects.remove(body, do_unlink=True)
    shell.name = "Body"
    return shell


def finish(name, spec, out_name, skip=("Mirror", "DoorHandles")):
    """Measure the finished model against its spec, save and export it."""
    bpy.context.view_layer.update()  # so wheels report where they were placed
    tris, lo, hi = 0, np.full(3, 1e9), np.full(3, -1e9)
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.data.vertices:
            continue
        obj.data.calc_loop_triangles()
        tris += len(obj.data.loop_triangles)
        if obj.name.startswith(skip):
            continue
        co = np.array([obj.matrix_world @ v.co for v in obj.data.vertices])
        lo, hi = np.minimum(lo, co.min(0)), np.maximum(hi, co.max(0))
    report = {
        "file": out_name, "triangles": tris, "length_m": round(float(hi[1] - lo[1]), 3),
        "width_m": round(float(hi[0] - lo[0]), 3), "height_m": round(float(hi[2]), 3),
    }
    for key in ("length_m", "width_m", "height_m"):
        assert abs(report[key] - spec[key]) <= 0.03, f"{name}: {key} is {report[key]}, spec says {spec[key]}"
    if not out_name.endswith("_traffic.glb"):
        os.makedirs(os.path.join(ROOT, "source_assets", "blender"), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "source_assets", "blender", name + ".blend"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(ROOT, "vehicles", name, out_name), export_format="GLB",
                              export_apply=True, export_yup=True)
    return report


def build_car(name, levels, out_name):
    spec, design = read_spec(name), CARS[name]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    length, width, height = spec["length_m"], spec["width_m"], spec["height_m"]
    radius, track, wheelbase = spec["wheel_radius_m"], spec["track_m"], spec["wheelbase_m"]
    floor = spec["ground_clearance_m"]
    hw, nose_y = width / 2, length / 2  # details are placed by their distance back from the nose
    front_d = spec["front_overhang_m"]
    axles_y = (nose_y - front_d, nose_y - front_d - wheelbase)
    m = materials(design["paint"])

    body = link("Body", body_cage(spec, design), [m["paint"], m["glass"], m["black"]])
    bpy.context.view_layer.objects.active = body
    mod = body.modifiers.new("Subdivision", "SUBSURF")
    mod.levels = levels
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # the smoothed surface sits inside its cage: scale it back out to the spec's size
    co = np.array([v.co[:] for v in body.data.vertices])
    lo, hi = co.min(0), co.max(0)
    for v in body.data.vertices:
        v.co.x *= width / (hi[0] - lo[0])
        v.co.y = (v.co.y - (hi[1] + lo[1]) / 2) * length / (hi[1] - lo[1])
        v.co.z = floor + (v.co.z - lo[2]) * (height - floor) / (hi[2] - lo[2])
    cut_arches(body, axles_y, hw - 0.05, radius, m["black"])

    p = Patches(body)
    nose_lift = design["stations"][-1][4]
    high_brake = height - 0.115
    lay_lamps(p, m, hw, design, fog_z=floor + nose_lift + 0.01, high_brake_z=high_brake)
    if design.get("learner"):
        learner = material("LearnerPlate", (1, 1, 1), rough=0.5, image=learner_image())
        p.add("LearnerPlate", learner, "rear", -hw * 0.6, -hw * 0.6 + 0.18, 1.15, 1.33, uv=True, lift=0.008)
        p.add("Trim", m["black"], "rear", 0.02, 0.36, 1.125, 1.14, cell=0.02, lift=0.01)
    if "bumper_top" in design:  # deep black front bumper that wraps round the corners
        low, high = floor + nose_lift, design["bumper_top"]
        p.add("Trim", m["black"], "front", -hw, hw, low, high, cell=0.06, lift=0.002)
        for face in ("right", "left"):
            p.add("Trim", m["black"], face, nose_y - 0.5, nose_y, low, high, cell=0.05, lift=0.002)
    if design.get("taxi_livery"):  # the South African minibus-taxi look: yellow band and flag-colour waves
        yellow = material("LiveryYellow", (0.95, 0.7, 0.03), rough=0.5)
        colours = (("LiveryRed", (0.75, 0.04, 0.06)), ("LiveryBlue", (0.0, 0.07, 0.42)),
                   ("LiveryGreen", (0.0, 0.4, 0.2)), ("LiveryGold", (0.95, 0.7, 0.03)))
        waves = [(colour, material(colour, rgb, rough=0.5)) for colour, rgb in colours]
        for face in ("right", "left"):
            band = [(d, design["belt"] - 0.075) for d in np.arange(0.55, length - 0.15, 0.05)]
            lay_ribbon(p, "LiveryYellow", yellow, face, nose_y, band, 0.06, 0.004)
            for k, (colour, mat) in enumerate(waves):
                path = []
                for d in np.arange(1.2, 3.42, 0.03):
                    along = (d - 1.2) / 2.2
                    swell = math.sin(math.pi * along) ** 0.7  # the waves meet at both ends
                    path.append((d, 1.0 + 0.075 * swell * math.sin(math.tau * along * 1.4 + k * 1.3)))
                lay_ribbon(p, colour, mat, face, nose_y, path, 0.035, 0.005 + 0.001 * k)
    handles = bmesh.new()
    arches = [(front_d, radius + 0.11, radius - 0.01), (front_d + wheelbase, radius + 0.11, radius - 0.01)]
    for front, back, sides in design["doors"]:
        for face in ("right", "left") if sides == "both" else (sides,):
            lay_door(p, handles, m, face, nose_y, front, back, floor + 0.2, design["belt"], arches)
    for face, lamp_name in (("right", "LampIndicatorRight"), ("left", "LampIndicatorLeft")):  # side repeaters
        d = design["doors"][0][0] - 0.2
        p.add(lamp_name, m[lamp_name], face, nose_y - d, nose_y - d + 0.07, design["belt"] - 0.15,
              design["belt"] - 0.125, cell=0.0125)
    p.finish()
    bmesh.ops.bevel(handles, geom=handles.edges[:], offset=0.004, segments=1, affect="EDGES")
    link("DoorHandles", handles, [m["paint"]], smooth_angle=50)
    make_mirrors(m, hw, nose_y, *design["mirror"], black=design.get("mirror_black", False))

    # --- cabin: an inner skin so nobody sees through the bodywork, then seats, dash and steering wheel ---
    inner = bmesh.new()
    inner.from_mesh(body.data)
    bmesh.ops.delete(inner, geom=[f for f in inner.faces if f.material_index != 0], context="FACES")
    mid_z = (height + floor) / 2
    for v in inner.verts:
        v.co = Vector((v.co.x * 0.97, v.co.y * 0.985, mid_z + (v.co.z - mid_z) * 0.965))
    bmesh.ops.reverse_faces(inner, faces=inner.faces[:])
    link("Interior", inner, [m["cabin"]], smooth_angle=60)

    top, sx = design["cushion"], design["seat_x"]
    seats = bmesh.new()
    for kind, d in design["rows"]:  # d is where the hips sit, in metres from the nose
        hip = nose_y - d
        if kind == "pair":
            for x in (-sx, sx):
                block(seats, (x, hip + 0.14, top - 0.07), (0.5, 0.5, 0.14))
                block(seats, (x, hip - 0.17, top + 0.3), (0.48, 0.12, 0.6), taper=0.9)
                block(seats, (x, hip - 0.2, top + 0.71), (0.26, 0.1, 0.18))
        else:
            wide = width - 0.42
            block(seats, (0.0, hip + 0.13, top - 0.05), (wide, 0.48, 0.14))
            block(seats, (0.0, hip - 0.17, top + 0.3), (wide, 0.12, 0.58), taper=0.95)
            for x in (-sx, sx):
                block(seats, (x, hip - 0.19, top + 0.68), (0.24, 0.1, 0.16))
    dash_d, dash_z, dash_size = design["dash"]
    block(seats, (0.0, nose_y - dash_d, dash_z), dash_size, slot=1)  # dashboard, behind the windscreen base
    if design["console"]:
        block(seats, (0.0, nose_y - design["rows"][0][1] + 0.07, floor + 0.22), (0.2, 1.1, 0.2), slot=1)
    bmesh.ops.bevel(seats, geom=seats.edges[:], offset=0.03, segments=2, affect="EDGES")
    link("Seats", seats, [m["seat"], m["cabin"]], smooth_angle=50)

    ring = bmesh.new()  # steering wheel on the right: these are right-hand-drive vehicles
    bmesh.ops.create_circle(ring, segments=20, radius=0.018)
    for v in ring.verts:
        v.co = Vector((v.co.x + 0.175, 0.0, v.co.y))
    bmesh.ops.spin(ring, geom=ring.verts[:] + ring.edges[:], axis=(0, 0, 1), cent=(0, 0, 0), angle=math.tau, steps=24)
    bmesh.ops.remove_doubles(ring, verts=ring.verts, dist=0.0005)
    block(ring, (0.0, 0.0, 0.0), (0.34, 0.035, 0.02))
    block(ring, (0.0, -0.085, 0.0), (0.035, 0.17, 0.02))
    wheel_obj = link("SteeringWheel", ring, [m["cabin"]], smooth_angle=50)
    steer_x, steer_d, steer_z, tilt = design["steering"]
    wheel_obj.location = (steer_x, nose_y - steer_d, steer_z)  # in front of the driver, on the right
    wheel_obj.rotation_euler = (math.radians(tilt), 0, 0)

    split_body(body, m)
    make_wheels(m, radius, track, axles_y)
    return finish(name, spec, out_name)


def box_body(x_half, y_back, y_front, z0, z1, rake, bevel):
    """A rounded box whose front leans back by `rake` at the top."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        lean = rake * (v.co.z + 0.5) if v.co.y > 0 else 0.0
        v.co = Vector((v.co.x * 2 * x_half, y_back + (v.co.y + 0.5) * (y_front - y_back) - lean,
                       z0 + (v.co.z + 0.5) * (z1 - z0)))
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bevel, segments=3, affect="EDGES")
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def build_city_bus(name="city_bus"):
    """MAN Lion's City 12: a low-floor 12 m bus. Passenger doors are on the left, the kerb side."""
    spec = read_spec(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    length, width, height = spec["length_m"], spec["width_m"], spec["height_m"]
    radius, floor = spec["wheel_radius_m"], spec["ground_clearance_m"]
    hw, nose_y, front_d = width / 2, length / 2, spec["front_overhang_m"]
    rear_d = front_d + spec["wheelbase_m"]
    axles_y = (nose_y - front_d, nose_y - rear_d)
    m = materials((0.04, 0.22, 0.55))
    roof = height - 0.16  # the last 160 mm is the roof-top air conditioner
    body = link("Body", box_body(hw, -nose_y, nose_y, floor, roof, 0.22, 0.11), [m["paint"], m["glass"], m["black"]],
                smooth_angle=40)
    cut_arches(body, axles_y, hw - 0.16, radius, m["black"], depth=0.72)
    p = Patches(body)
    dark = m["dark_glass"]
    p.add("Windows", dark, "front", -hw + 0.13, hw - 0.13, 1.05, 2.42, cell=0.1, round_r=0.09)
    p.add("Trim", m["black"], "front", -0.95, 0.95, 2.52, 2.78, cell=0.1, round_r=0.04)  # destination board
    p.add("Windows", dark, "rear", -0.95, 0.95, 1.75, 2.45, cell=0.1, round_r=0.08)
    p.add("Windows", dark, "right", nose_y - 1.75, nose_y - 0.45, 1.15, 2.28, cell=0.1, round_r=0.06)  # driver
    doors = ((0.85, 2.15), (5.75, 7.05))  # left side, metres from the nose
    d = 2.0
    while d + 1.4 <= length - 0.5:
        p.add("Windows", dark, "right", nose_y - d - 1.4, nose_y - d, 1.05, 2.28, cell=0.1, round_r=0.06)
        if not any(a - 0.1 < d + 1.4 and d < b + 0.1 for a, b in doors) and d > 2.2:
            p.add("Windows", dark, "left", nose_y - d - 1.4, nose_y - d, 1.05, 2.28, cell=0.1, round_r=0.06)
        d += 1.5
    handles = bmesh.new()
    for a, b in doors:
        p.add("Windows", dark, "left", nose_y - b + 0.06, nose_y - a - 0.06, floor + 0.22, 2.28, cell=0.1, round_r=0.05)
        p.add("Trim", m["black"], "left", nose_y - (a + b) / 2 - 0.02, nose_y - (a + b) / 2 + 0.02, floor + 0.12,
              2.34, cell=0.1, lift=0.009)
        lay_door(p, handles, m, "left", nose_y, a, b, floor + 0.12, 2.36, [])
    handles.free()
    lay_lamps(p, m, hw, {"dzf": 0.05, "dzr": 0.15}, high_brake_z=2.6)
    p.finish()
    make_mirrors(m, hw, nose_y, 0.2, 2.0, scale=1.5)
    pod = bmesh.new()
    block(pod, (0.0, nose_y - 4.6, roof + 0.07), (1.9, 3.2, 0.18))
    bmesh.ops.bevel(pod, geom=pod.edges[:], offset=0.05, segments=2, affect="EDGES")
    link("RoofUnit", pod, [m["rim"]], smooth_angle=50)
    split_body(body, m)
    make_wheels(m, radius, spec["track_m"], axles_y, width=0.28, dual_rear=True, half_width=hw)
    return finish(name, spec, name + ".glb")


def build_light_truck(name="light_truck"):
    """Isuzu NPR 400: a cab-over light truck with a dropside load body."""
    spec = read_spec(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    length, width, height = spec["length_m"], spec["width_m"], spec["height_m"]
    radius = spec["wheel_radius_m"]
    hw, nose_y, front_d = width / 2, length / 2, spec["front_overhang_m"]
    rear_d = front_d + spec["wheelbase_m"]
    axles_y = (nose_y - front_d, nose_y - rear_d)
    m = materials((0.9, 0.9, 0.88))
    cab_back, cab_floor = 1.72, 0.5  # the cab ends 1.72 m from the nose
    body = link("Body", box_body(hw, nose_y - cab_back, nose_y, cab_floor, height, 0.3, 0.07),
                [m["paint"], m["glass"], m["black"]], smooth_angle=40)
    cut_arches(body, axles_y[:1], hw - 0.05, radius, m["black"])
    p = Patches(body)
    dark = m["dark_glass"]
    p.add("Trim", m["black"], "front", -hw, hw, cab_floor, 0.80, cell=0.08, lift=0.002)  # bumper
    p.add("Windows", dark, "front", -hw + 0.1, hw - 0.1, 1.38, 2.08, cell=0.08, round_r=0.07)
    handles = bmesh.new()
    arches = [(front_d, radius + 0.11, radius - 0.01)]
    for face in ("right", "left"):
        p.add("Windows", dark, face, nose_y - 1.32, nose_y - 0.42, 1.38, 2.03, cell=0.08, round_r=0.06)
        lay_door(p, handles, m, face, nose_y, 0.3, 1.5, 0.62, 1.34, arches)
    lay_lamps(p, m, hw, {"dzf": 0.0}, rear=False)
    p.finish()
    link("DoorHandles", handles, [m["paint"]], smooth_angle=50)
    make_mirrors(m, hw, nose_y, 0.25, 1.75, scale=1.3)

    deck = bmesh.new()
    deck_front, deck_z, side_h, thick = 1.85, 0.95, 0.42, 0.045
    mid_y = nose_y - (deck_front + length) / 2
    deck_len = length - deck_front
    block(deck, (0, mid_y, deck_z + 0.04), (width, deck_len, 0.08))
    for x in (hw - thick / 2, -hw + thick / 2):
        block(deck, (x, mid_y, deck_z + 0.08 + side_h / 2), (thick, deck_len, side_h))
    block(deck, (0, -nose_y + thick / 2, deck_z + 0.08 + side_h / 2), (width, thick, side_h))
    block(deck, (0, nose_y - deck_front - thick / 2, deck_z + 0.5), (width, thick, 0.95))  # headboard
    link("LoadBody", deck, [material("LoadBody", (0.45, 0.47, 0.5), rough=0.6, metallic=0.3)], smooth_angle=30)
    frame = bmesh.new()
    for x in (-0.38, 0.38):
        block(frame, (x, nose_y - (1.2 + length - 0.1) / 2, 0.80), (0.08, length - 1.3, 0.22))
    block(frame, (-0.72, nose_y - 2.6, 0.68), (0.5, 0.75, 0.4))  # fuel tank
    block(frame, (0, -nose_y + 0.04, 0.72), (width - 0.3, 0.06, 0.1))  # rear under-run bar
    link("Chassis", frame, [m["black"]], smooth_angle=30)
    for lamp_name, x0, x1 in (("LampIndicatorRight", 0.8, 0.92), ("LampIndicatorLeft", -0.92, -0.8),
                              ("LampBrake", 0.62, 0.78), ("LampBrake", -0.78, -0.62),
                              ("LampReverse", 0.5, 0.6), ("LampReverse", -0.6, -0.5)):
        bm = bmesh.new()
        block(bm, ((x0 + x1) / 2, -nose_y + 0.02, 0.86), (x1 - x0, 0.03, 0.12))
        existing = bpy.data.objects.get(lamp_name)
        if existing is None:
            link(lamp_name, bm, [m[lamp_name]])
        else:
            extra = link(lamp_name + "B", bm, [m[lamp_name]])
            bpy.context.view_layer.objects.active = existing
            existing.select_set(True)
            extra.select_set(True)
            bpy.ops.object.join()
            bpy.ops.object.select_all(action="DESELECT")
    split_body(body, m)
    make_wheels(m, radius, spec["track_m"], axles_y, width=0.2, dual_rear=True, half_width=hw)
    return finish(name, spec, name + ".glb")


def build_motorcycle(name="motorcycle"):
    """Honda Ace 125: a small commuter motorcycle."""
    spec = read_spec(name)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    length, width, height = spec["length_m"], spec["width_m"], spec["height_m"]
    radius, floor = spec["wheel_radius_m"], spec["ground_clearance_m"]
    nose_y = length / 2
    front_y = nose_y - radius
    rear_y = front_y - spec["wheelbase_m"]
    seat_top = 0.79  # published seat height
    m = materials((0.6, 0.03, 0.03))
    for wheel_name, y in (("WheelFL", front_y), ("WheelRL", rear_y)):
        obj = wheel(wheel_name, radius, 1, [m["tyre"], m["rim"], m["black"]], width=0.09)
        obj.location = (0, y, radius)
    head = Vector((0, front_y - 0.3, 0.97))  # steering head: the fork leans back about 24 degrees
    frame = bmesh.new()
    for x in (-0.085, 0.085):
        beam(frame, (x, front_y, radius), (x, head.y, head.z), 0.045)  # fork legs
        beam(frame, (x * 1.5, rear_y, radius), (x * 1.5, rear_y + 0.2, seat_top - 0.1), 0.04)  # rear shocks
        beam(frame, (x * 1.3, rear_y, radius), (x * 1.3, rear_y + 0.55, radius + 0.03), 0.045)  # swing arm
    beam(frame, head, (0, head.y - 0.55, seat_top - 0.12), 0.06)  # backbone
    beam(frame, (0, head.y - 0.5, seat_top - 0.1), (0, rear_y - 0.2, seat_top - 0.06), 0.05)  # under the seat
    beam(frame, (0, head.y - 0.05, head.z - 0.15), (0, front_y - 0.42, floor + 0.2), 0.05)  # down tube
    beam(frame, (-width / 2, head.y - 0.03, head.z + 0.03), (width / 2, head.y - 0.03, head.z + 0.03), 0.03)
    block(frame, (0, -nose_y + 0.125, seat_top - 0.02), (0.24, 0.25, 0.025))  # carrier, the rearmost part
    link("Frame", frame, [m["black"]], smooth_angle=30)
    red = bmesh.new()
    block(red, (0, head.y - 0.33, seat_top + 0.02), (0.27, 0.46, 0.2), taper=0.8)  # fuel tank
    block(red, (0, head.y - 0.8, seat_top - 0.2), (0.24, 0.36, 0.2))  # side panels
    bmesh.ops.bevel(red, geom=red.edges[:], offset=0.03, segments=2, affect="EDGES")
    link("Body", red, [m["paint"]], smooth_angle=50)
    guards = bmesh.new()  # mudguards that follow the tyres
    for y, start, end in ((front_y, 35, 150), (rear_y, 75, 170)):
        angles = [math.radians(a) for a in np.linspace(start, end, 8)]
        points = [(0, y + (radius + 0.04) * math.cos(a), radius + (radius + 0.04) * math.sin(a)) for a in angles]
        for one, two in zip(points, points[1:]):
            beam(guards, one, two, 0.012, wide=0.12)
    link("Mudguards", guards, [m["paint"]], smooth_angle=50)
    seat = bmesh.new()
    block(seat, (0, head.y - 0.87, seat_top - 0.045), (0.26, 0.62, 0.09))
    bmesh.ops.bevel(seat, geom=seat.edges[:], offset=0.03, segments=2, affect="EDGES")
    link("Seats", seat, [m["seat"]], smooth_angle=50)
    engine = bmesh.new()
    block(engine, (0, front_y - 0.62, floor + 0.17), (0.3, 0.36, 0.34))
    beam(engine, (0, front_y - 0.5, floor + 0.3), (0, front_y - 0.42, floor + 0.5), 0.14)  # cylinder
    beam(engine, (0.14, front_y - 0.5, floor + 0.1), (0.17, rear_y - 0.1, radius + 0.03), 0.06, slot=1)  # exhaust
    bmesh.ops.bevel(engine, geom=engine.edges[:], offset=0.02, segments=2, affect="EDGES")
    link("Engine", engine, [material("Engine", (0.2, 0.2, 0.22), rough=0.45, metallic=0.8), m["rim"]], smooth_angle=50)
    lamp = bmesh.new()
    made = bmesh.ops.create_uvsphere(lamp, u_segments=16, v_segments=10, radius=0.085)
    for v in made["verts"]:
        v.co = Vector((v.co.x, head.y + 0.1 + v.co.y * 0.7, head.z - 0.13 + v.co.z))
    link("LampHead", lamp, [m["LampHead"]], smooth_angle=60)
    for lamp_name, centre, size in (
        ("LampTail", (0, -nose_y + 0.27, seat_top - 0.08), (0.1, 0.04, 0.06)),
        ("LampIndicatorRight", (0.14, head.y + 0.06, head.z - 0.16), (0.05, 0.04, 0.04)),
        ("LampIndicatorLeft", (-0.14, head.y + 0.06, head.z - 0.16), (0.05, 0.04, 0.04)),
    ):
        bm = bmesh.new()
        block(bm, centre, size)
        if lamp_name != "LampTail":
            block(bm, (centre[0] * 1.1, -nose_y + 0.3, seat_top - 0.1), size)
        link(lamp_name, bm, [m[lamp_name]])
    mirrors, glass = bmesh.new(), bmesh.new()
    top = height - 0.045
    for sign in (1, -1):
        x = sign * (width / 2 - 0.1)
        beam(mirrors, (x, head.y - 0.03, head.z + 0.03), (x, head.y - 0.05, top), 0.012)
        block(mirrors, (x, head.y - 0.045, top), (0.12, 0.02, 0.08))
        block(glass, (x, head.y - 0.058, top), (0.105, 0.004, 0.066))
    link("MirrorArms", mirrors, [m["black"]])
    link("MirrorGlass", glass, [m["mirror"]])
    return finish(name, spec, name + ".glb", skip=("~",))


def main():
    wanted = sys.argv[1:] or ["hatchback", "sedan", "minibus_taxi", "light_truck", "city_bus", "motorcycle"]
    for name in wanted:
        if name in CARS:
            print("REPORT", build_car(name, 2, name + ".glb"))
            if name == "hatchback":
                print("REPORT", build_car(name, 1, "hatchback_traffic.glb"))
        else:
            print("REPORT", {"light_truck": build_light_truck, "city_bus": build_city_bus,
                             "motorcycle": build_motorcycle}[name]())


if __name__ == "__main__":
    sys.exit(main())
