"""Neutral scene -> JSON that the Blender worker reads beside the shared mesh files."""
import json
from pathlib import Path


def write(s, folder):
    d = {k: v for k, v in s.items() if k != "meshes"}
    d["meshes"] = list(s["meshes"])
    path = Path(folder) / "neutral.json"
    path.write_text(json.dumps(d))
    return path
