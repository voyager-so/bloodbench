"""A metal ball over any number of matte balls in a regular grid."""
from vork import render, write_scene

SIDE = 316
gap = 40 / SIDE
steps = [(i - (SIDE - 1) / 2) * gap for i in range(SIDE)]
places = [[x, 0.35 * gap, z] for z in steps for x in steps]

scene = {
    "version": 2,
    "render": {"resolution": [1280, 720]},
    "nodes": [
        {"type": "camera", "translation": [0, 5.5, 24], "target": [0, 0, 2],
         "material": {"program": "std/camera", "inputs": {"lens": 35}}},
        {"type": "mesh", "geometry": {"std": "grid", "size": [120, 120]},
         "materials": [{"inputs": {"base_color": [0.3, 0.25, 0.19], "specular_weight": 0}}]},
        {"type": "mesh", "geometry": {"std": "sphere", "radius": 1.2, "segments": 128, "rings": 64},
         "translation": [0, 1.6, 8],
         "materials": [{"inputs": {"base_color": [0.85, 0.85, 0.85], "base_metalness": 1,
                                   "specular_roughness": 0.3}}]},
        {"type": "mesh", "geometry": {"std": "sphere", "radius": 0.35 * gap},
         "instances": {"attributes": {"TRANSLATION": {"type": "vec3", "data": places}}},
         "materials": [{"inputs": {"base_color": [0.46, 0.43, 0.39], "specular_weight": 0}}]},
        {"type": "light", "shape": "rectangle", "translation": [-14, 18, 10], "target": [0, 0, 0],
         "size": 1, "energy": 24000, "color": [1, 0.9, 0.75]},
        {"type": "light", "shape": "environment", "color": [0.55, 0.65, 0.85]},
    ],
}
write_scene(scene, "grid100k.json")
render("grid100k.json", "grid100k.png", profile="std/path")
