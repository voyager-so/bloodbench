"""Neutral scene -> vork scene JSON plus shared mesh files."""
import json
from pathlib import Path


def material(m):
    i = dict(base_color=list(m["base"]), specular_roughness=m["rough"], base_metalness=m["metal"], specular_ior=1.5)
    if m.get("matte"):
        i["specular_weight"] = 0
    return dict(inputs=i)


def geometry(name, mesh, buffers, file):
    nv, ni = len(mesh.p), len(mesh.idx)
    at = 16
    for key, kind, count, size in (("P", "vec3", nv, 12), ("N", "vec3", nv, 12), ("UV", "vec2", nv, 8), ("I", "u32", ni, 4)):
        buffers[f"{name}_{key}"] = dict(type=kind, file=file, offset=at, count=count)
        at += count * size
    return dict(attributes=dict(POSITION=f"{name}_P", NORMAL=f"{name}_N", TEXCOORD_0=f"{name}_UV"), indices=f"{name}_I")


def light(l, n):
    return dict(type="light", name=f"light{n}", shape="rectangle", translation=list(l["eye"]), target=list(l["aim"]),
                size=l["w"], size_y=l["h"], energy=l["energy"], color=list(l["color"]), visible_camera=False)


def document(s, mesh_dir="."):
    buffers, geo = {}, {}
    for name, mesh in s["meshes"].items():
        geo[name] = geometry(name, mesh, buffers, f"{mesh_dir}/{name}.bbm")
    nodes, materials = [], {k: material(m) for k, m in s["materials"].items()}
    for k, o in enumerate(s["objects"]):
        n = dict(type="mesh", name=f"o{k}", geometry=o["mesh"], materials=[o["mat"]], translation=list(o["at"]),
                 rotation=list(o["quat"]))
        sc = o["scale"]
        n["scale"] = [sc] * 3 if isinstance(sc, (int, float)) else list(sc)
        nodes.append(n)
    for k, b in enumerate(s["batches"]):
        c, file = b["count"], f"{mesh_dir}/batch{k}.bin"
        for key, kind, at in (("T", "vec3", 0), ("R", "vec4", 12 * c), ("S", "vec3", 28 * c)):
            buffers[f"batch{k}_{key}"] = dict(type=kind, file=file, offset=at, count=c)
        nodes.append(dict(type="mesh", name=f"batch{k}", geometry=b["mesh"], materials=[b["mat"]], instances=dict(
            attributes=dict(TRANSLATION=f"batch{k}_T", ROTATION=f"batch{k}_R", SCALE=f"batch{k}_S"))))
    nodes += [light(l, k) for k, l in enumerate(s["lights"])]
    nodes.append(dict(type="light", name="sky", shape="environment", color=list(s["env"]), energy=1))
    c = s["camera"]
    inputs = dict(lens=c["lens"], sensor_width=36, fit="horizontal", use_dof=False)
    nodes.append(dict(type="camera", name="cam", translation=list(c["eye"]), target=list(c["aim"]),
                      material=dict(program="std/camera", inputs=inputs)))
    return dict(version=2, buffers=buffers, geometry=geo, materials=materials, nodes=nodes, render=dict(resolution=list(s["size"]), fps=24))


def write(s, folder):
    path = Path(folder) / "scene.json"
    path.write_text(json.dumps(document(s), indent=1))
    return path
