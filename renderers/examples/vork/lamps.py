"""Matte blocks under any number of small coloured lamps."""
import numpy as np
from vork import render, write_scene

from scatter import scatter

COUNT = 1024
COLORS = [[1, 0.72, 0.42], [1, 0.86, 0.66], [0.62, 0.8, 1], [1, 0.5, 0.3]]

blocks, turns, sizes = scatter(240, 12, 2.1, 0.7, height=(0.2, 0.7), size=(0.7, 1.3), seed=3)
columns = round(0.75 * COUNT ** 0.5)
lamps, _, power = scatter(COUNT, columns, 24 / columns, 0.8, height=(2.6, 4.6), size=(0.15, 1), seed=5)

scene = {
    "version": 2,
    "render": {"resolution": [1280, 720]},
    "nodes": [
        {"type": "camera", "translation": [0, 1.7, 19], "target": [0, 1.3, 0],
         "material": {"program": "std/camera", "inputs": {"lens": 28}}},
        {"type": "mesh", "geometry": {"std": "grid", "size": [60, 80]},
         "materials": [{"inputs": {"base_color": [0.22, 0.21, 0.2], "specular_weight": 0}}]},
        {"type": "mesh", "geometry": {"std": "sphere", "radius": 0.7, "segments": 128, "rings": 64},
         "translation": [-1.6, 0.7, 13],
         "materials": [{"inputs": {"base_color": [0.85, 0.85, 0.85], "base_metalness": 1,
                                   "specular_roughness": 0.3}}]},
        {"type": "light", "shape": "environment", "color": [0, 0, 0]},
    ],
    "geometry": {"block": {"std": "box", "size": [0.8, 1.4, 0.8]}},
    "materials": {"block": {"inputs": {"base_color": [0.45, 0.42, 0.4], "specular_weight": 0}}},
}
for at, turn, size in zip(blocks.tolist(), turns.tolist(), sizes.tolist()):
    scene["nodes"].append({"type": "mesh", "geometry": "block", "materials": ["block"],
                           "translation": at, "rotation": {"euler": [0, turn, 0]}, "scale": [size] * 3})
for i, (at, watts) in enumerate(zip(lamps.tolist(), 9216 / COUNT * power)):
    scene["nodes"].append({"type": "light", "shape": "rectangle", "size": 0.04, "translation": at,
                           "rotation": {"euler": [-np.pi / 2, 0, 0]}, "energy": watts, "color": COLORS[i % 4],
                           "visible_camera": False})

write_scene(scene, "lamps.json")
render("lamps.json", "lamps.png", profile="std/path")
