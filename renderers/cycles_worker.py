"""A persistent Blender with Cycles on the GPU, driven by JSON lines like the other two sessions.

blender -b --factory-startup --python cycles_worker.py -- METAL|OPTIX
Requests: load {scene}, set {cycles: {...}, render: {...}}, edit {kind, ...}, render {out}, quit.
"""
import json
import sys
import time

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

DEVICE = sys.argv[sys.argv.index("--") + 1]
TO_BLENDER = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))
out = sys.stdout
state = {}


def reply(**kw):
    out.write("\n" + json.dumps(dict(ok=True, **kw)) + "\n")
    out.flush()


def place(at, quat=(0, 0, 0, 1), scale=1.):
    s = (scale,) * 3 if isinstance(scale, (int, float)) else scale
    return TO_BLENDER @ Matrix.LocRotScale(Vector(at), Quaternion((quat[3], *quat[:3])), Vector(s))


def look(ob, eye, aim):
    e, a = TO_BLENDER @ Vector(eye), TO_BLENDER @ Vector(aim)
    ob.matrix_world = Matrix.LocRotScale(e, (a - e).to_track_quat("-Z", "Y"), None)


def material(name, m):
    b = bpy.data.materials.new(name)
    b.use_nodes = True
    i = b.node_tree.nodes["Principled BSDF"].inputs
    i["Base Color"].default_value = (*m["base"], 1)
    i["Roughness"].default_value = m["rough"]
    i["Metallic"].default_value = m["metal"]
    i["IOR"].default_value = 1.5
    i["Transmission Weight"].default_value = 0.
    if m.get("matte"):
        i["Specular IOR Level"].default_value = 0
    return b


def read_mesh(folder, name):
    raw = np.fromfile(f"{folder}/{name}.bbm", np.uint8)
    n, count = (int(x) for x in raw[4:12].view(np.uint32))
    a = 16
    p = raw[a:a + 12 * n].view(np.float32).reshape(-1, 3)
    nm = raw[a + 12 * n:a + 24 * n].view(np.float32).reshape(-1, 3)
    uv = raw[a + 24 * n:a + 32 * n].view(np.float32).reshape(-1, 2)
    idx = raw[a + 32 * n:a + 32 * n + 4 * count].view(np.uint32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(n)
    me.vertices.foreach_set("co", p.ravel())
    me.loops.add(count)
    me.loops.foreach_set("vertex_index", idx.astype(np.int32))
    me.polygons.add(count // 3)
    me.polygons.foreach_set("loop_start", np.arange(0, count, 3, dtype=np.int32))
    layer = me.uv_layers.new(name="UVMap")
    t = uv[idx].copy()
    t[:, 1] = 1 - t[:, 1]
    layer.data.foreach_set("uv", t.ravel())
    me.update(calc_edges=True)
    me.shade_smooth()
    me.normals_split_custom_set_from_vertices(nm.astype(np.float64))
    return me


def instancer(name, mesh, mat, path, count):
    """Geometry Nodes 'Instance on Points', the usual fast way to place many copies in Blender."""
    raw = np.fromfile(path, np.float32)
    p, q, s = raw[:3 * count], raw[3 * count:7 * count].reshape(-1, 4), raw[7 * count:]
    col = bpy.context.scene.collection
    src = bpy.data.objects.new(name + ".source", mesh)
    mesh.materials.clear()
    mesh.materials.append(mat)
    col.objects.link(src)
    src.hide_render = True
    me = bpy.data.meshes.new(name)
    me.vertices.add(count)
    me.vertices.foreach_set("co", p)
    me.attributes.new("rot", "QUATERNION", "POINT").data.foreach_set("value", q[:, [3, 0, 1, 2]].ravel())
    me.attributes.new("scl", "FLOAT_VECTOR", "POINT").data.foreach_set("vector", s)
    ob = bpy.data.objects.new(name, me)
    col.objects.link(ob)
    ob.matrix_world = TO_BLENDER
    g = bpy.data.node_groups.new(name, "GeometryNodeTree")
    for way in ("INPUT", "OUTPUT"):
        g.interface.new_socket("Geometry", in_out=way, socket_type="NodeSocketGeometry")
    new, link = g.nodes.new, g.links.new
    a, z, points, place_, info = (new(k) for k in ("NodeGroupInput", "NodeGroupOutput", "GeometryNodeMeshToPoints",
                                                  "GeometryNodeInstanceOnPoints", "GeometryNodeObjectInfo"))
    info.inputs["Object"].default_value = src
    info.inputs["As Instance"].default_value = True
    link(a.outputs[0], points.inputs[0])
    link(points.outputs[0], place_.inputs["Points"])
    link(info.outputs["Geometry"], place_.inputs["Instance"])
    for key, kind, to in (("rot", "QUATERNION", "Rotation"), ("scl", "FLOAT_VECTOR", "Scale")):
        n = new("GeometryNodeInputNamedAttribute")
        n.data_type = kind
        n.inputs["Name"].default_value = key
        link(next(o for o in n.outputs if o.enabled), place_.inputs[to])
    link(place_.outputs[0], z.inputs[0])
    ob.modifiers.new("instances", "NODES").node_group = g


def load(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    folder = path.rsplit("/", 1)[0]
    s = json.load(open(path))
    sc = bpy.context.scene
    r, c = sc.render, sc.cycles
    r.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = DEVICE
    p.refresh_devices()
    used = []
    for d in p.devices:
        d.use = d.type == DEVICE
        if d.use:
            used.append(d.name)
    if not used:
        raise RuntimeError(f"no {DEVICE} device")
    c.device = "GPU"
    r.use_persistent_data = True
    r.resolution_x, r.resolution_y = s["size"]
    r.resolution_percentage = 100
    r.use_compositing = r.use_sequencer = False
    mats = {k: material(k, m) for k, m in s["materials"].items()}
    base = {k: read_mesh(folder, k) for k in s["meshes"]}
    objects = []
    for k, o in enumerate(s["objects"]):
        ob = bpy.data.objects.new(f"o{k}", base[o["mesh"]])
        if not ob.data.materials:
            ob.data.materials.append(None)
        sc.collection.objects.link(ob)
        ob.material_slots[0].link = "OBJECT"
        ob.material_slots[0].material = mats[o["mat"]]
        ob.matrix_world = place(o["at"], o["quat"], o["scale"])
        objects.append(ob)
    for k, b in enumerate(s["batches"]):
        instancer(f"batch{k}", base[b["mesh"]], mats[b["mat"]], f"{folder}/batch{k}.bin", b["count"])
    for k, l in enumerate(s["lights"]):
        d = bpy.data.lights.new(f"L{k}", "AREA")
        d.shape, d.size, d.size_y = "RECTANGLE", l["w"], l["h"]
        d.energy, d.color = l["energy"], l["color"]
        ob = bpy.data.objects.new(f"L{k}", d)
        sc.collection.objects.link(ob)
        look(ob, l["eye"], l["aim"])
        ob.visible_camera = False
    world = bpy.data.worlds.new("world")
    sc.world = world
    world.use_nodes = True
    nodes = world.node_tree.nodes
    bg = nodes.get("Background") or nodes.new("ShaderNodeBackground")
    bg.inputs["Color"].default_value = (*s["env"], 1)
    bg.inputs["Strength"].default_value = 1
    q = s["camera"]
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    cd.sensor_fit, cd.sensor_width, cd.lens = "HORIZONTAL", 36, q["lens"]
    cd.clip_start, cd.clip_end = .01, 10000
    look(cam, q["eye"], q["aim"])
    r.fps = 24
    state.clear()
    state.update(scene=s, mats=mats, objects=objects, cam=cam)
    return used


def edit(kind):
    s = state["scene"]
    e = s["edits"][kind]
    if kind == "material":
        i = state["mats"][e[0]].node_tree.nodes["Principled BSDF"].inputs["Roughness"]
        i.default_value = e[1]
    elif kind == "camera":
        q = s["camera"]
        look(state["cam"], [a + b for a, b in zip(q["eye"], e)], q["aim"])
    else:
        o = s["objects"][e[0]]
        state["objects"][e[0]].matrix_world = place([a + b for a, b in zip(o["at"], e[1])], o["quat"], o["scale"])


def main():
    reply(op="hello", version=bpy.app.version_string, build=bpy.app.build_hash.decode())
    for line in sys.stdin:
        if not line.strip():
            continue
        q = json.loads(line)
        t = time.perf_counter()
        try:
            extra = {}
            if q["op"] == "load":
                extra["devices"] = load(q["scene"])
            elif q["op"] == "set":
                for k, v in q.get("cycles", {}).items():
                    setattr(bpy.context.scene.cycles, k, v)
                for k, v in q.get("render", {}).items():
                    setattr(bpy.context.scene.render, k, v)
                for o in bpy.data.objects:
                    if o.type == "LIGHT" and "light_mis" in q:
                        o.data.cycles.use_multiple_importance_sampling = q["light_mis"]
            elif q["op"] == "edit":
                edit(q["kind"])
            elif q["op"] == "render":
                r = bpy.context.scene.render
                im = r.image_settings
                exr = q["out"].endswith(".exr")
                im.file_format = "OPEN_EXR" if exr else "PNG"
                im.color_mode = "RGB"
                im.color_depth = q.get("depth", "16" if exr else "8")
                r.filepath = q["out"]
                bpy.ops.render.render(write_still=True)
            elif q["op"] == "quit":
                reply()
                break
            reply(inside=time.perf_counter() - t, **extra)
        except Exception as err:
            out.write("\n" + json.dumps(dict(ok=False, error=repr(err))) + "\n")
            out.flush()


main()
