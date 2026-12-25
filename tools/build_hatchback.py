#!/usr/bin/env python3
"""Build the hatchback model from its VehicleSpec.

    python3 tools/build_hatchback.py           (needs: pip install bpy opencv-python)

Reads   vehicles/hatchback/hatchback_spec.tres       the only source of dimensions
Writes  vehicles/hatchback/hatchback.glb             player car
        vehicles/hatchback/hatchback_traffic.glb     lighter copy for traffic
        source_assets/blender/hatchback.blend

Blender frame: nose towards +Y, the car's right side is +X (right-hand drive side), z up.
Exported to glTF that becomes the game's frame: nose towards -Z, right is +X, y up.
This is the one-street-test model: the outside only. Windows are dark; the cockpit comes later.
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
FOLDER = os.path.join(ROOT, "vehicles", "hatchback")
TEX = os.path.join(ROOT, "source_assets", "textures")
PLATE = "OFF CLU WP"


def read_spec():
    text = open(os.path.join(FOLDER, "hatchback_spec.tres")).read()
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


def body_cage(spec):
    """Quad cage for the body: one ring of points per station, tail to nose.

    Points and stations are doubled up a few centimetres apart wherever the real car has a crisp edge
    (sill, shoulder, roof rail, bumper faces, roof ends, cowl), so the smoothed surface keeps flat panels
    and tight corners instead of turning into a bubble.
    """
    length, half_w, top = spec["length_m"], spec["width_m"] / 2, spec["height_m"]
    floor = spec["ground_clearance_m"]
    roof_w = half_w * 0.70
    #   y (m from centre), top, belt, width factor, floor lift
    # Proportions of a real B-segment hatchback, measured from the nose (see docs/vehicle_proportions.md):
    # the front wheels sit 0.82 m back, the windscreen starts 0.42 m behind them and reaches the roof 1.93 m
    # from the nose, and the roof ends 3.62 m back over the rear wheels.
    #   from nose (m), top, belt, width factor, floor lift       tail first
    stations = [
        (3.972, 0.96, 0.87, 0.88, 0.15),  # 0 tail face
        (3.945, 1.04, 0.91, 0.955, 0.04),  # 1
        (3.90, 1.10, 0.955, 0.98, 0.0),  # 2 bottom of the back window
        (3.72, 1.335, 0.99, 0.995, 0.0),  # 3
        (3.62, 1.40, 0.985, 1.0, 0.0),  # 4 back edge of the roof, back of the quarter glass
        (3.42, 1.435, 0.965, 1.0, 0.0),  # 5 front of the quarter glass
        (3.36, 1.44, 0.962, 1.0, 0.0),  # 6 back of the rear door glass
        (2.80, 1.462, 0.938, 1.0, 0.0),  # 7 front of the rear door glass
        (2.72, 1.462, 0.935, 1.0, 0.0),  # 8 front of the B pillar
        (2.01, 1.452, 0.918, 1.0, 0.0),  # 9 front edge of the roof
        (1.93, 1.425, 0.915, 1.0, 0.0),  # 10 top of the windscreen
        (1.24, 0.995, 0.905, 1.0, 0.0),  # 11 bottom of the windscreen
        (1.17, 0.965, 0.895, 1.0, 0.0),  # 12 back edge of the bonnet
        (0.40, 0.86, 0.80, 0.985, 0.0),  # 13
        (0.11, 0.775, 0.72, 0.95, 0.02),  # 14 front edge of the bonnet
        (0.03, 0.70, 0.64, 0.905, 0.05),  # 15
        (0.0, 0.60, 0.56, 0.84, 0.15),  # 16 nose face
    ]
    reference_length, reference_height = 3.972, 1.462
    scale_y, scale_z = length / reference_length, top / reference_height
    stations = [(reference_length / 2 - s[0],) + s[1:] for s in stations]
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
        house = [(hw * 0.95, z_belt + 0.018), (roof_w + 0.035, z_top - 0.1), (roof_w, z_top - 0.045),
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
    for i in (4, 6, 8, 9, 10):  # quarter, rear door and front door glass: the belt-to-rail band
        paint_slot(i, 8, 1)
    for i in (5, 7):  # black C and B pillars
        paint_slot(i, 8, 2)
    for i in (2, 3, 10):  # back window and windscreen: the top bands on the sloping stations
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


def wheel(name, radius, side, materials):
    """Tyre and alloy rim, turned about the x axis. side is +1 for the right, -1 for the left."""
    width, rim_r = 0.195, radius * 0.67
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
            "front": (lambda a, z: Vector((a, 4, z)), Vector((0, -1, 0))),
            "rear": (lambda a, z: Vector((a, -4, z)), Vector((0, 1, 0))),
            "right": (lambda a, z: Vector((3, a, z)), Vector((-1, 0, 0))),
            "left": (lambda a, z: Vector((-3, a, z)), Vector((1, 0, 0))),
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


def build(spec, levels, out_name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    length, width, height = spec["length_m"], spec["width_m"], spec["height_m"]
    radius, track, wheelbase = spec["wheel_radius_m"], spec["track_m"], spec["wheelbase_m"]
    front_axle = length / 2 - spec["front_overhang_m"]
    rear_axle = front_axle - wheelbase

    paint = material("Paint", (0.8, 0.2, 0.03), rough=0.35, metallic=0.1)
    glass = material("Glass", (0.1, 0.14, 0.16), rough=0.04, metallic=0.2, alpha=0.42)
    cabin = material("Interior", (0.055, 0.055, 0.06), rough=0.9)
    seat_cloth = material("SeatCloth", (0.13, 0.13, 0.15), rough=0.95)
    black = material("TrimBlack", (0.02, 0.02, 0.022), rough=0.55)
    tyre = material("Tyre", (0.025, 0.025, 0.027), rough=0.9)
    rim = material("Rim", (0.72, 0.73, 0.75), rough=0.3, metallic=0.9)
    plate = material("Plate", (1, 1, 1), rough=0.5, image=plate_image())

    body = link("Body", body_cage(spec), [paint, glass, black])
    bpy.context.view_layer.objects.active = body
    mod = body.modifiers.new("Subdivision", "SUBSURF")
    mod.levels = levels
    bpy.ops.object.modifier_apply(modifier=mod.name)
    # the smoothed surface sits inside its cage: scale it back out to the spec's size
    co = np.array([v.co[:] for v in body.data.vertices])
    lo, hi = co.min(0), co.max(0)
    floor = spec["ground_clearance_m"]
    for v in body.data.vertices:
        v.co.x *= width / (hi[0] - lo[0])
        v.co.y = (v.co.y - (hi[1] + lo[1]) / 2) * length / (hi[1] - lo[1])
        v.co.z = floor + (v.co.z - lo[2]) * (height - floor) / (hi[2] - lo[2])

    for y in (front_axle, rear_axle):  # wheel arches
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=radius + 0.065, depth=0.52,
                                            rotation=(0, math.pi / 2, 0))
        for side in (1, -1):
            cutter = bpy.context.active_object if side == 1 else cutter.copy()
            if side == -1:
                cutter.data = cutter.data.copy()
                bpy.context.scene.collection.objects.link(cutter)
            cutter.location = (side * (width / 2 - 0.05), y, radius - 0.01)
            cutter.data.materials.clear()
            for _ in range(3):
                cutter.data.materials.append(black)
            for poly in cutter.data.polygons:
                poly.material_index = 2
            cut = body.modifiers.new("Arch", "BOOLEAN")
            cut.object, cut.operation, cut.solver = cutter, "DIFFERENCE", "EXACT"
            cut.material_mode = "TRANSFER"
            bpy.context.view_layer.objects.active = body
            bpy.ops.object.modifier_apply(modifier=cut.name)
            bpy.data.objects.remove(cutter if side == -1 else cutter.copy(), do_unlink=True) if side == -1 else None
    for obj in [o for o in bpy.data.objects if o.name.startswith("Cylinder")]:
        bpy.data.objects.remove(obj, do_unlink=True)

    # --- lamps, trim and plates laid on the body ------------------------------------------
    p = Patches(body)
    lamp = {
        "LampHead": material("LampHead", (0.92, 0.94, 0.96), 0.15, emission=(1.0, 0.97, 0.9)),
        "LampDaytime": material("LampDaytime", (0.95, 0.95, 0.97), 0.2, emission=(1, 1, 1)),
        "LampIndicatorLeft": material("LampIndicatorLeft", (0.95, 0.5, 0.05), 0.25, emission=(1.0, 0.45, 0.0)),
        "LampIndicatorRight": material("LampIndicatorRight", (0.95, 0.5, 0.05), 0.25, emission=(1.0, 0.45, 0.0)),
        "LampTail": material("LampTail", (0.55, 0.02, 0.02), 0.25, emission=(1.0, 0.03, 0.02)),
        "LampBrake": material("LampBrake", (0.7, 0.03, 0.03), 0.2, emission=(1.0, 0.05, 0.03)),
        "LampReverse": material("LampReverse", (0.93, 0.93, 0.95), 0.2, emission=(1, 1, 1)),
        "LampPlate": material("LampPlate", (0.9, 0.9, 0.9), 0.3, emission=(1, 1, 0.95)),
    }
    hw = width / 2
    nose_y = length / 2  # details below are placed by their distance back from the nose
    housing = material("LampHousing", (0.015, 0.015, 0.017), rough=0.35)
    p.add("LampHousing", housing, "front", hw * 0.4, hw * 0.93, 0.53, 0.72, round_r=0.035, lift=0.003, mirror=True)
    p.add("LampHousing", housing, "rear", hw * 0.4, hw * 0.96, 0.822, 1.018, round_r=0.03, lift=0.003, mirror=True)
    # front: headlamps inboard, amber indicators at the outer corners, daytime strip beneath
    p.add("LampHead", lamp["LampHead"], "front", hw * 0.44, hw * 0.74, 0.585, 0.70, round_r=0.03, mirror=True)
    p.add("LampIndicatorRight", lamp["LampIndicatorRight"], "front", hw * 0.755, hw * 0.90, 0.60, 0.70, round_r=0.025)
    p.add("LampIndicatorLeft", lamp["LampIndicatorLeft"], "front", -hw * 0.90, -hw * 0.755, 0.60, 0.70, round_r=0.025)
    p.add("LampDaytime", lamp["LampDaytime"], "front", hw * 0.46, hw * 0.86, 0.545, 0.57, cell=0.012, mirror=True)
    p.add("Trim", black, "front", -hw * 0.40, hw * 0.40, 0.60, 0.69, round_r=0.02)
    p.add("LampReverse", lamp["LampReverse"], "front", hw * 0.6, hw * 0.74, 0.3, 0.36, round_r=0.02, mirror=True)
    p.add("Plates", plate, "front", -0.26, 0.26, 0.42, 0.53, uv=True, lift=0.008)
    # rear: indicators outermost, tail above brake, reverse inboard, high brake lamp, plate and its light
    p.add("LampIndicatorRight", lamp["LampIndicatorRight"], "rear", hw * 0.78, hw * 0.93, 0.84, 1.00, round_r=0.025)
    p.add("LampIndicatorLeft", lamp["LampIndicatorLeft"], "rear", -hw * 0.93, -hw * 0.78, 0.84, 1.00, round_r=0.025)
    p.add("LampTail", lamp["LampTail"], "rear", hw * 0.56, hw * 0.77, 0.925, 1.00, mirror=True)
    p.add("LampBrake", lamp["LampBrake"], "rear", hw * 0.56, hw * 0.77, 0.84, 0.915, mirror=True)
    p.add("LampReverse", lamp["LampReverse"], "rear", hw * 0.43, hw * 0.55, 0.84, 0.915, mirror=True)
    p.add("LampBrake", lamp["LampBrake"], "rear", -0.17, 0.17, height - 0.115, height - 0.09, cell=0.0125)
    p.add("Plates", plate, "rear", -0.26, 0.26, 0.60, 0.71, uv=True, lift=0.008)
    learner = material("LearnerPlate", (1, 1, 1), rough=0.5, image=learner_image())
    p.add("LearnerPlate", learner, "rear", -hw * 0.6, -hw * 0.6 + 0.18, 1.15, 1.33, uv=True, lift=0.008)
    p.add("Trim", black, "rear", 0.02, 0.36, 1.125, 1.14, cell=0.02, lift=0.01)
    p.add("LampPlate", lamp["LampPlate"], "rear", -0.2, 0.2, 0.72, 0.735, cell=0.0075, lift=0.01)
    # sides: shut lines, handles and repeaters
    for face, sign in (("right", 1), ("left", -1)):
        for y in (nose_y - 1.30, nose_y - 2.76):  # front edge of the front door, and the B pillar line
            p.add("Trim", black, face, y - 0.006, y + 0.006, 0.34, 0.93, cell=0.006 if False else 0.04, lift=0.003)
        p.add("Trim", black, face, nose_y - 3.38, nose_y - 3.37, 0.72, 0.93, cell=0.04, lift=0.003)  # rear door, over the arch
        p.add("Trim", black, face, nose_y - 2.92, nose_y - 1.30, 0.335, 0.347, cell=0.06, lift=0.003)
        for y in (nose_y - 2.66, nose_y - 3.3):
            p.add("Trim", black, face, y, y + 0.14, 0.80, 0.825, lift=0.012)
        name = "LampIndicatorRight" if sign > 0 else "LampIndicatorLeft"
        p.add(name, lamp[name], face, nose_y - 1.1, nose_y - 1.03, 0.78, 0.805, cell=0.0125)
    parts = p.finish()

    # mirrors
    bm = bmesh.new()
    for sign in (1, -1):
        made = bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.5)
        for v in made["verts"]:
            v.co = Vector((v.co.x * 0.2 + sign * (hw + 0.09), v.co.y * 0.09 + nose_y - 1.42, v.co.z * 0.13 + 0.985))
    mirrors = link("Mirrors", bm, [paint], smooth_angle=60)

    # --- cabin: an inner skin so nobody sees through the bodywork, then seats, dash and steering wheel ---
    inner = bmesh.new()
    inner.from_mesh(body.data)
    bmesh.ops.delete(inner, geom=[f for f in inner.faces if f.material_index != 0], context="FACES")
    mid_z = (height + spec["ground_clearance_m"]) / 2
    for v in inner.verts:
        v.co = Vector((v.co.x * 0.97, v.co.y * 0.985, mid_z + (v.co.z - mid_z) * 0.965))
    bmesh.ops.reverse_faces(inner, faces=inner.faces[:])
    link("Interior", inner, [cabin], smooth_angle=60)

    def block(bm_, centre, size, slot=0, taper=1.0):
        made = bmesh.ops.create_cube(bm_, size=1.0)
        for v in made["verts"]:
            squeeze = taper if v.co.z > 0 else 1.0
            v.co = Vector((centre[0] + v.co.x * size[0] * squeeze, centre[1] + v.co.y * size[1],
                           centre[2] + v.co.z * size[2]))
        for f in {f for v in made["verts"] for f in v.link_faces}:
            f.material_index = slot

    floor_z = spec["ground_clearance_m"] + 0.12
    axle = nose_y - spec["front_overhang_m"]  # y of the front wheels
    # Seating of a small hatchback: the driver's hips are about 1.32 m behind the front wheels and 0.5 m
    # above the road; rear passengers' hips are about 0.37 m ahead of the rear wheels.
    hip_front, hip_rear = axle - 1.32, axle - wheelbase + 0.37
    cushion_top = 0.41
    seats = bmesh.new()
    for x in (-0.36, 0.36):  # front seats
        block(seats, (x, hip_front + 0.14, cushion_top - 0.07), (0.5, 0.5, 0.14))
        block(seats, (x, hip_front - 0.17, cushion_top + 0.3), (0.48, 0.12, 0.6), taper=0.9)
        block(seats, (x, hip_front - 0.2, cushion_top + 0.71), (0.26, 0.1, 0.18))
    block(seats, (0.0, hip_rear + 0.13, cushion_top - 0.05), (1.26, 0.48, 0.14))  # back bench
    block(seats, (0.0, hip_rear - 0.17, cushion_top + 0.3), (1.26, 0.12, 0.58), taper=0.95)
    for x in (-0.36, 0.36):
        block(seats, (x, hip_rear - 0.19, cushion_top + 0.68), (0.24, 0.1, 0.16))
    block(seats, (0.0, axle - 0.72, 0.84), (1.36, 0.46, 0.26), slot=1)  # dashboard, behind the windscreen base
    block(seats, (0.0, axle - 1.25, floor_z + 0.1), (0.2, 1.1, 0.2), slot=1)  # centre console
    bmesh.ops.bevel(seats, geom=seats.edges[:], offset=0.03, segments=2, affect="EDGES")
    link("Seats", seats, [seat_cloth, cabin], smooth_angle=50)

    ring = bmesh.new()  # steering wheel on the right: this is a right-hand-drive car
    bmesh.ops.create_circle(ring, segments=20, radius=0.018)
    for v in ring.verts:
        v.co = Vector((v.co.x + 0.175, 0.0, v.co.y))
    bmesh.ops.spin(ring, geom=ring.verts[:] + ring.edges[:], axis=(0, 0, 1), cent=(0, 0, 0), angle=math.tau, steps=24)
    bmesh.ops.remove_doubles(ring, verts=ring.verts, dist=0.0005)
    block(ring, (0.0, 0.0, 0.0), (0.34, 0.035, 0.02))
    block(ring, (0.0, -0.085, 0.0), (0.035, 0.17, 0.02))
    wheel_obj = link("SteeringWheel", ring, [cabin], smooth_angle=50)
    wheel_obj.location = (0.36, axle - 0.98, 0.97)  # in front of the driver, on the right
    wheel_obj.rotation_euler = (math.radians(-68), 0, 0)

    # split the body by material so glass and trim are their own objects
    bm = bmesh.new()
    bm.from_mesh(body.data)
    split = {}
    for slot, name in ((1, "Glass"), (2, "Arches")):
        chosen = [f for f in bm.faces if f.material_index == slot]
        geom = bmesh.ops.split(bm, geom=chosen)["geom"]
        part = bmesh.new()
        table = {}
        for face in [g for g in geom if isinstance(g, bmesh.types.BMFace)]:
            part.faces.new([table.setdefault(v.index, part.verts.new(v.co)) for v in face.verts])
        split[name] = link(name, part, [glass if slot == 1 else black], smooth_angle=40)
        bmesh.ops.delete(bm, geom=[g for g in geom if isinstance(g, bmesh.types.BMFace)], context="FACES")
    bm.to_mesh(body.data)
    bm.free()
    bm = bmesh.new()
    bm.from_mesh(body.data)
    body.data.materials.clear()
    link_body = link("BodyShell", bm, [paint], smooth_angle=40)
    bpy.data.objects.remove(body, do_unlink=True)
    link_body.name = "Body"

    wheels = {}
    for name, side, y in (("WheelFL", -1, front_axle), ("WheelFR", 1, front_axle),
                          ("WheelRL", -1, rear_axle), ("WheelRR", 1, rear_axle)):
        obj = wheel(name, radius, side, [tyre, rim, black])
        obj.location = (side * track / 2, y, radius)
        wheels[name] = obj

    tris = 0
    for obj in bpy.data.objects:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            tris += len(obj.data.loop_triangles)
    shell = np.array([link_body.matrix_world @ v.co for v in link_body.data.vertices])
    size = shell.max(0) - shell.min(0)
    report = {
        "file": out_name, "triangles": tris,
        "length_m": round(float(size[1]), 3), "width_m": round(float(size[0]), 3),
        "height_m": round(float(shell.max(0)[2]), 3), "clearance_m": round(float(shell.min(0)[2]), 3),
        "objects": sorted(o.name for o in bpy.data.objects),
    }
    for key in ("length_m", "width_m", "height_m"):
        assert abs(report[key] - spec[key]) <= 0.02, f"{key} is {report[key]}, spec says {spec[key]}"
    if out_name == "hatchback.glb":
        os.makedirs(os.path.join(ROOT, "source_assets", "blender"), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(ROOT, "source_assets", "blender", "hatchback.blend"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(FOLDER, out_name), export_format="GLB", export_apply=True,
                              export_yup=True)
    return report


def main():
    spec = read_spec()
    for levels, name in ((2, "hatchback.glb"), (1, "hatchback_traffic.glb")):
        print("REPORT", build(spec, levels, name))


if __name__ == "__main__":
    sys.exit(main())
