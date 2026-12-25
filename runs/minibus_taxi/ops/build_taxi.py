"""Build the minibus taxi with the vehicle skill, then add what the skill has no part type for:
the taxi livery (yellow band, flag-colour waves) and the passenger benches.

    blender -b --factory-startup -P runs/minibus_taxi/ops/build_taxi.py -- --skill <skill> [--render views] [--samples N]

Everything before `extras()` is the skill's own build (build.py main, unrolled so the extras land
before the save and the export).
"""
import json
import math
import os
import sys
import time

import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

argv = sys.argv[sys.argv.index("--") + 1:]
opt = dict(zip(argv[::2], argv[1::2]))
RUN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(opt["--skill"], "blender"))
import build  # noqa: E402  (the skill's build module)
import common as C  # noqa: E402
import export  # noqa: E402
import render_views  # noqa: E402

LENGTH = 5.38


def y_of(d):
    """Skill frame: the nose is at y = -length / 2 and +X is the vehicle's left."""
    return d - LENGTH / 2


def flat(name, rgb, rough=0.45):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def in_poly(y, z, poly):
    inside = False
    for (y0, z0), (y1, z1) in zip(poly, poly[1:] + poly[:1]):
        if (z0 > z) != (z1 > z) and y < y0 + (z - z0) * (y1 - y0) / (z1 - z0):
            inside = not inside
    return inside


def ribbon(tree, bms, side, path, width, lift):
    """A strip laid on one flank along a path of (metres from the nose, height). bms is (body mesh,
    door mesh): the part of the strip that lies on the front door goes into the door's mesh, so it
    swings with the door."""
    bm = None
    pairs = []
    for i, (d, z) in enumerate(path):
        before, after = path[max(i - 1, 0)], path[min(i + 1, len(path) - 1)]
        along = Vector((after[0] - before[0], after[1] - before[1])).normalized()
        pair = []
        for offset in (width / 2, -width / 2):
            hit, _, _, _ = tree.ray_cast(Vector((side * 5, y_of(d - along.y * offset), z + along.x * offset)),
                                         Vector((-side, 0, 0)))
            pair.append(None if hit is None else hit + Vector((side * lift, 0, 0)))
        pairs.append(pair)
    for (one, two), (d0, z0), (d1, z1) in zip(zip(pairs, pairs[1:]), path, path[1:]):
        if None not in one and None not in two:
            bm = bms[1] if in_poly(y_of((d0 + d1) / 2), (z0 + z1) / 2, DOOR) else bms[0]
            bm.faces.new([bm.verts.new(co) for co in (one[0], two[0], two[1], one[1])])


def extras(st):
    deps = bpy.context.evaluated_depsgraph_get()
    skin = bmesh.new()
    for ob in bpy.data.objects:  # the painted outside: body and door skins
        if ob.type == "MESH" and (ob == st["body"] or ob.name.endswith("_Skin")):
            mesh = ob.evaluated_get(deps).to_mesh()
            mesh.transform(ob.matrix_world)
            skin.from_mesh(mesh)
    tree = BVHTree.FromBMesh(skin)
    colours = {"Livery_Yellow": (0.95, 0.68, 0.02), "Livery_Red": (0.78, 0.04, 0.06), "Livery_Blue": (0.0, 0.08, 0.45),
               "Livery_Green": (0.0, 0.42, 0.22), "Livery_Gold": (0.9, 0.62, 0.1), "Livery_Black": (0.02, 0.02, 0.02)}
    meshes = {(name, part): bmesh.new() for name in colours for part in ("Body", "Door_FL", "Door_FR")}

    def on(name, side):
        return meshes[(name, "Body")], meshes[(name, "Door_FL" if side > 0 else "Door_FR")]

    steps = [0.45 + 0.04 * k for k in range(121)]  # along the flank, 0.45 m to 5.25 m from the nose
    for side in (1, -1):
        # yellow band just under the windows (its top edge measured at 1.30 to 1.39 m on the photo)
        ribbon(tree, on("Livery_Yellow", side), side, [(d, 1.325) for d in steps], 0.07, 0.004)
        # waves in the flag's colours, from the middle of the body forward to a flag block by the headlamp
        for k, name in enumerate(("Livery_Red", "Livery_Blue", "Livery_Green", "Livery_Gold", "Livery_Black")):
            path = []
            for i in range(61):
                along = i / 60
                d = 2.85 - 2.05 * along
                swell = math.sin(math.pi * min(1.0, along * 1.15)) ** 0.8
                path.append((d, 1.03 + 0.085 * swell * math.sin(math.tau * along * 1.25 + k * 1.25)))
            ribbon(tree, on(name, side), side, path, 0.05 if k < 4 else 0.02, 0.005 + 0.001 * k)
        for k, name in enumerate(("Livery_Red", "Livery_Green", "Livery_Blue")):  # flag block
            z = 1.11 - 0.075 * k
            ribbon(tree, on(name, side), side, [(d, z) for d in (0.80, 0.70, 0.60, 0.50, 0.44)], 0.07, 0.009)
    mats = {name: flat(name, rgb) for name, rgb in colours.items()}
    for (name, part), bm in meshes.items():
        if not bm.faces:
            continue
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.0005)
        mesh = bpy.data.meshes.new(f"{name}_{part}")
        bm.to_mesh(mesh)
        mesh.materials.append(mats[name])
        ob = bpy.data.objects.new(f"{name}_{part}", mesh)
        bpy.context.scene.collection.objects.link(ob)
        holder = st["body"] if part == "Body" else bpy.data.objects[part + "_Skin"]
        ob.parent = holder
        ob.matrix_parent_inverse = holder.matrix_world.inverted()
    seats = bmesh.new()  # four passenger benches behind the front seats
    for d in (2.25, 3.05, 3.85, 4.70):
        for centre, size in (((0.0, y_of(d) - 0.13, 0.93), (1.5, 0.46, 0.14)), ((0.0, y_of(d) + 0.17, 1.28), (1.5, 0.12, 0.6))):
            made = bmesh.ops.create_cube(seats, size=1.0)
            for v in made["verts"]:
                v.co = Vector((centre[0] + v.co.x * size[0], centre[1] + v.co.y * size[1], centre[2] + v.co.z * size[2]))
    mesh = bpy.data.meshes.new("Cabin_Benches")
    seats.to_mesh(mesh)
    mesh.materials.append(bpy.data.materials["Interior"])
    ob = bpy.data.objects.new("Cabin_Benches", mesh)
    ob["zstack"] = "interior"
    bpy.context.scene.collection.objects.link(ob)
    ob.parent = st["body"]


spec, curves, parts = build.load(RUN)
DOOR = [tuple(p) for p in next(p for p in parts["panels"] if p["name"] == "Door_FL")["poly"]]
log = {"id": spec["id"], "blender": bpy.app.version_string}
t0 = time.time()
st = build.model(RUN, spec, curves, parts, log)
build.checks(RUN, spec, parts, st, log)
extras(st)
log["triangles"] = C.tri_count([o for o in bpy.data.objects if o.get("zstack") != "stage"])
build.save_blend(os.path.join(RUN, spec["id"] + ".blend"))
log["export"] = export.export(RUN, spec["id"], st["pivots"])
if opt.get("--render"):
    render_views.render(RUN, opt["--render"].split(","), "beauty", samples=int(opt.get("--samples", 32)), pivots=st["pivots"])
log["seconds"] = round(time.time() - t0, 1)
log["pass"] = bool(log.get("doorsPass") and log.get("crushPass") and not log.get("panelsMissing")
                   and log["export"].get("reimport", {}).get("doorsPass"))
json.dump(log, open(os.path.join(RUN, "checks", "build.json"), "w"), indent=2)
print("TRIANGLES", log["triangles"], "EXPORT", json.dumps(log["export"])[:300])
print("BUILD", "PASS" if log["pass"] else "FAIL")
