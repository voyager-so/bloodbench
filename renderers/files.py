"""Binary files beside a scene: meshes and instance batches."""
from pathlib import Path

import numpy as np

import meshes as M

SCATTER = ("count", "nx", "spacing", "jitter", "y0", "y1", "s0", "s1", "seed")


def write(s, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, mesh in s["meshes"].items():
        mesh.write(folder / f"{name}.bbm")
    for k, b in enumerate(s["batches"]):
        p, yaw, sc = M.scatter(*(b[q] for q in SCATTER))
        zero = np.zeros_like(yaw)
        with open(folder / f"batch{k}.bin", "wb") as f:
            for a in (p, np.stack([zero, np.sin(yaw / 2), zero, np.cos(yaw / 2)], -1), np.repeat(sc[:, None], 3, 1)):
                np.asarray(a, np.float32).tofile(f)
