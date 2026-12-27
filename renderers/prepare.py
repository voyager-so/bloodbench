"""Write every engine's scene files on this machine: prepare.py WORK BLOODSHOT [scene ...]"""
import sys
from pathlib import Path

import emit_blood
import emit_neutral
import emit_vork
import files
import scenes

EDITS = ("material", "camera", "geometry")


def main():
    work, blood = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    films = blood / "src/examples/studies"
    films.mkdir(parents=True, exist_ok=True)
    for name in sys.argv[3:] or scenes.SCENES:
        s = scenes.load(name)
        folder = work / name
        files.write(s, folder)
        emit_vork.write(s, folder)
        emit_neutral.write(s, folder)
        for e in EDITS:
            t = scenes.load(name, e)
            (folder / f"scene-{e}.json").write_text(emit_vork.json.dumps(emit_vork.document(t)))
        emit_blood.write(s, films, f"bb_{name}")
        print(name, "ready", flush=True)


if __name__ == "__main__":
    main()
