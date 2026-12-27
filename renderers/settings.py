"""The configuration file. Paths in it are relative to the file itself."""
import json
from pathlib import Path

PATHS = ("work", "out", "home", "bloodshot", "blender", "box", "run")


def load(file):
    base = Path(file).resolve().parent
    c = dict(short=[], skip={}, bloodshot_oidn=True, box="") | json.loads(Path(file).read_text())
    for k in PATHS:
        c[k] = str(base / c[k]) if c[k] else ""
    c["versions"] = json.loads((Path(c["run"]) / "versions.json").read_text())
    c["vork"] = {c["versions"]["vork"]["version"]: str(base / c["vork"])}
    return c
