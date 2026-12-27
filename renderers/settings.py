"""The configuration file. Paths in it are relative to the file itself."""
import json
from pathlib import Path

PATHS = ("work", "out", "home", "bloodshot", "blender", "box")


def load(file):
    base = Path(file).resolve().parent
    c = dict(short=[], skip={}, bloodshot_oidn=True, box="") | json.loads(Path(file).read_text())
    for k in PATHS:
        c[k] = str(base / c[k]) if c[k] else ""
    c["vork"] = {k: str(base / p) for k, p in c["vork"].items()}
    return c
