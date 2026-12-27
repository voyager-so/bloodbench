"""Timings and pictures of one scene in all engines: measure.py CONFIG.json SCENE STEP [ROUND]

Steps: ref (converged pictures), error (pictures for the error at each sample count), time (the same settings timed, one
round, engines in rotating order), start (program start to first picture alone, to repeat it), edit (small edits in the
kept session, one round). Every row goes to OUT/SCENE/rows.jsonl. A step that has its rows is skipped, so a stopped run
continues.
"""
import json
import sys
import time
from pathlib import Path

import scenes
import settings
from engines import Bloodshot, Cycles, Vork

FIXED = (1, 4, 16, 64, 256)
SEEDS = (3, 4, 5)
REF = dict(seeds=(11, 12, 13, 14))
EDITS = ("material", "camera", "geometry")


class VorkArm:
    """std/path with the scene's bounce limit and no clamp; everything else as shipped. Its denoiser always prefilters the guides (3 passes)."""
    def __init__(self, c, name, scene, out, build):
        self.scene, self.out, self.work = scene, out, Path(c["work"]) / name
        self.s = Vork(c["vork"][build], c["home"], out / f"{build}.log")
        b = scene["bounces"]
        self.profile = out / "profile.json"
        self.profile.write_text(json.dumps(dict(version=1, base="std/path", secondary=dict(
            bounces=b, diffuse=dict(bounces=b), glossy=dict(bounces=b), transmission=dict(bounces=b), indirect_clamp=0), sampling=dict(noise_target=None))))

    def open(self, edit=None):
        return self.s.open(self.work / (f"scene-{edit}.json" if edit else "scene.json"))

    edit = open

    def modes(self):
        return ["raw", "dn"]

    def render(self, out, mode, n, seed):
        if mode in ("path", "final", "previs"):
            return self.s.render(out, f"std/{mode}")
        return self.s.render(out, self.profile, samples=n, seed=seed, denoise=mode == "dn")

    def picture(self, stem, kind):
        """Path to ask for, path that appears."""
        return (f"{stem}.%06d.exr", f"{stem}.000000.exr") if kind == "exr" else (f"{stem}.png",) * 2


class BloodArm:
    """Trace3D as documented; its bounce N shades N surfaces, the other two shade N + 1, hence the + 1. The film's controls carry the settings, seeds are frames so that nothing is rebuilt."""
    def __init__(self, c, name, scene, out, build):
        self.c, self.name, self.scene, self.out = c, name, scene, out
        self.now, self.s, self.oidn = None, None, None
        self.values = {}

    def start(self, oidn):
        if self.s and self.oidn == oidn:
            return
        if self.s:
            self.s.close()
        env = dict(BLOODSHOT_DENOISE="oidn") if oidn else {}
        if oidn == "3":         # guides prefiltered and full precision, as the other two do
            env.update(BLOODSHOT_DENOISE_AUX="prefilter", BLOODSHOT_DENOISE_F32=1)
        self.s = Bloodshot(self.c["bloodshot"], f"bb_{self.name}", self.c["home"], self.out / "blood.log", self.c["box"], **env)
        self.oidn, self.now = oidn, None

    def open(self, edit=None):
        self.start(self.oidn or False)

    def edit(self, kind):
        s = self.scene
        base = dict(material=s["materials"][s["edits"]["material"][0]]["rough"], camera=0., geometry=0.)
        to = dict(material=s["edits"]["material"][1], camera=s["edits"]["camera"][0], geometry=s["edits"]["geometry"][1][1])
        for k in EDITS:
            base[k] = to[k] if k == kind else base[k]
        self.values = base
        return self.s.set(**base)

    def modes(self):
        # dn: one pass of Open Image Denoise, its default; dn3: three passes, as vork and Cycles do; filter: its own.
        # Outside macOS it has no Open Image Denoise and ignores the setting without a word.
        # ris, risdn, risdn3, risfilter: the same with its setting for many lamps, 8 light candidates per pixel that are
        # shared between neighbouring pixels
        mac, many = self.c["bloodshot_oidn"], len(self.scene["lights"]) >= 16
        if not mac:
            return ["raw", "filter"] + (["ris", "risfilter"] if many else [])
        return ["raw", "dn", "dn3"] + ([] if self.scene["short"] else ["filter"]) + (["ris", "risdn", "risdn3"] if many else [])

    def render(self, out, mode, n, seed):
        self.start({"dn": "1", "dn3": "3", "risdn": "1", "risdn3": "3"}.get(mode, False))
        q = dict(bounces=self.scene["bounces"] + 1, candidates=8 if mode.startswith("ris") else 0,
                 passes=3 if mode in ("filter", "risfilter") else 0, adaptive=0., firefly=0., photons=0, spp=1024)
        if mode == "default":
            q.update(bounces=8, spp=32, firefly=18.)
        if mode == "ref":               # hundreds go into the film's control, the rest is the frame
            q["seed"], seed = seed // 100 * 100, seed % 100
        if q != self.now:
            self.s.set(**dict(dict(seed=0), **q), **self.values)
            self.now = q
        return self.s.render(out, at=f"f{seed}", **({} if mode == "default" else dict(spp=n)))

    def picture(self, stem, kind):
        return (f"{stem}.{kind}",) * 2


class CyclesArm:
    """Light tree, no clamp, persistent data, denoising on the GPU."""
    def __init__(self, c, name, scene, out, build):
        self.scene, self.path, self.optix = scene, Path(c["work"]) / name / "neutral.json", c["device"] == "OPTIX"
        self.many = len(scene["lights"]) > 32
        self.s = Cycles(c["blender"], c["device"], c["home"], out / "cycles.log")

    def open(self, edit=None):
        return self.s.load(self.path)

    def edit(self, kind):
        return self.s.edit(kind)

    def modes(self):
        # dn: guides prefiltered (3 passes, its default); dn1: one pass, as Bloodshot does by default; odn: OptiX
        return ["raw", "dn", "dn1"] + (["odn"] if self.optix else []) + (["mis", "misdn"] if self.many and not self.scene["short"] else [])

    def render(self, out, mode, n, seed):
        b = self.scene["bounces"]
        if mode == "default":           # a new file in Blender with the GPU chosen; it denoises on the CPU
            self.s.set(render=dict(use_persistent_data=False), samples=4096, use_adaptive_sampling=True, adaptive_threshold=.01, use_denoising=True,
                       denoiser="OPENIMAGEDENOISE", denoising_use_gpu=False, denoising_prefilter="ACCURATE", max_bounces=12, diffuse_bounces=4,
                       glossy_bounces=4, transmission_bounces=12, volume_bounces=0, transparent_max_bounces=8, sample_clamp_direct=0,
                       sample_clamp_indirect=10, blur_glossy=1, use_light_tree=True, light_sampling_threshold=.01, seed=seed, extra=dict(light_mis=True))
        else:
            # with many small lamps, experts switch "Multiple Importance" off on the lamps; mis keeps Blender's default
            self.s.set(render=dict(use_persistent_data=True), max_bounces=b, diffuse_bounces=b, glossy_bounces=b, transmission_bounces=b, volume_bounces=b,
                       transparent_max_bounces=64, sample_clamp_direct=0, sample_clamp_indirect=0, blur_glossy=0, use_light_tree=True, light_sampling_threshold=0,
                       use_adaptive_sampling=False, use_denoising=mode in ("dn", "dn1", "odn", "misdn"), denoiser="OPTIX" if mode == "odn" else "OPENIMAGEDENOISE",
                       denoising_use_gpu=True, denoising_prefilter="NONE" if mode == "dn1" else "ACCURATE", samples=n, seed=seed,
                       extra=dict(light_mis=mode in ("mis", "misdn", "ref") or not self.many))
        return self.s.render(out, depth="32" if mode == "ref" else "16" if str(out).endswith("exr") else "8")

    def picture(self, stem, kind):
        return (f"{stem}.{kind}",) * 2


def arms(c, name):
    every = [("cycles", CyclesArm), ("bloodshot", BloodArm), *((f"vork-{k}", VorkArm) for k in c["vork"])]
    return [(key, arm) for key, arm in every if key not in c["skip"].get(name, ())]


def ladder(mode):
    return tuple(n for n in FIXED if n > 1) if mode in ("filter", "risfilter") else FIXED


def defaults(key, scene):
    """What someone gets who chooses nothing but the GPU."""
    return [] if scene["short"] else dict(cycles=["default"], bloodshot=["default"]).get(key, ["path", "final", "previs"])


class Log:
    def __init__(self, folder):
        self.path = folder / "rows.jsonl"
        self.rows = [json.loads(x) for x in open(self.path)] if self.path.exists() else []

    def has(self, **q):
        return any(all(r.get(k) == x for k, x in q.items()) for r in self.rows)

    def add(self, **row):
        row["when"] = round(time.time(), 1)
        self.rows.append(row)
        with open(self.path, "a") as f:
            f.write(json.dumps(row) + "\n")
        print({k: (round(x, 3) if isinstance(x, float) else x) for k, x in row.items() if k not in ("when", "detail")}, flush=True)


def detail(reply):
    return {k: reply[k] for k in ("timing", "elapsed_ms", "inside", "reuse") if k in reply} or {
        k: reply["result"][k] for k in ("timing", "reuse") if k in reply.get("result", {})}


def reference(c, name, scene, out, log):
    """Four independent parts per engine, so that their spread gives the reference's own error."""
    n = c["ref_spp"].get(name, c["ref_spp"]["default"])
    for key, arm in arms(c, name):
        cap = 1024                                  # Bloodshot stops at 1,024 a picture; more parts can be added later
        parts = [(s, k) for s in REF["seeds"] for k in range(n // cap)]
        todo = [(s, k) for s, k in parts if not log.has(step="ref", engine=key, seed=s, part=k)]
        if not todo:
            continue
        a = arm(c, name, scene, out, key.split("-")[-1])
        a.open()
        for s, k in todo:
            ask, get = a.picture(str(out / f"{key}-ref-{s}-{k}"), "exr")
            r = a.render(ask, "ref", cap, 100 * k + s if key == "bloodshot" else 100 * s + k)
            log.add(step="ref", engine=key, seed=s, part=k, spp=cap, seconds=r["seconds"], file=Path(get).name)
        a.s.close()


def errors(c, name, scene, out, log):
    for key, arm in arms(c, name):
        a = arm(c, name, scene, out, key.split("-")[-1])
        a.open()
        extra = defaults(key, scene)
        for mode in [*a.modes(), *extra]:
            for n in (0,) if mode in extra else ladder(mode):
                for s in SEEDS[:1] if mode in extra or scene["short"] and n == 256 else SEEDS:
                    if log.has(step="error", engine=key, mode=mode, n=n, seed=s):
                        continue
                    ask, get = a.picture(str(out / f"{key}-{mode}-{n}-{s}"), "exr")
                    r = a.render(ask, mode, n, s)
                    log.add(step="error", engine=key, mode=mode, n=n, seed=s, seconds=r["seconds"], file=Path(get).name)
        a.s.close()


def timing(c, name, scene, out, log, turn, start_only=False):
    order = arms(c, name)
    order = order[turn % len(order):] + order[:turn % len(order)]
    for key, arm in order:
        if log.has(step="first" if start_only else "time-done", engine=key, round=turn):
            continue
        a = arm(c, name, scene, out, key.split("-")[-1])
        t = a.open()
        ask, _ = a.picture(str(out / f"{key}-t"), "png")
        clean = next(m for m in ("dn3", "dn", "filter") if m in a.modes())      # three denoiser passes in every engine that has them
        r = a.render(ask, clean, 16, 1)
        log.add(step="first", engine=key, mode=clean, round=turn, seconds=r["since_start"], open=(t or {}).get("seconds"), detail=detail(r))
        if start_only:
            a.s.close()
            continue
        extra = defaults(key, scene)
        for mode in [*a.modes(), *extra]:
            steps = (0,) if mode in extra else ladder(mode)
            long = key == "cycles" and mode == "default"        # minutes in some scenes: timed in the first round only, no warm-up
            if long and turn:
                continue
            if not long:
                a.render(ask, mode, steps[0], 1)      # warm this setting
            for n in steps:
                if scene["short"] and n == 256 and turn:       # the short mode times its longest picture once
                    continue
                for k in range(1 if long or n in (64, 256) else 2):
                    r = a.render(ask, mode, n, 2 + k)
                    log.add(step="time", engine=key, mode=mode, n=n, round=turn, seconds=r["seconds"], detail=detail(r))
        ask, _ = a.picture(str(out / f"{key}-t"), "exr")    # how much of a short render is saving the PNG?
        a.render(ask, clean, 16, 1)
        for k in range(2):
            r = a.render(ask, clean, 16, 2 + k)
            log.add(step="exr", engine=key, mode=clean, n=16, round=turn, seconds=r["seconds"], detail=detail(r))
        a.s.close()
        log.add(step="time-done", engine=key, round=turn)


def edits(c, name, scene, out, log, turn):
    """At 16 samples denoised, and at the sample count where the engine reaches the denoised target in best.json. The short mode takes 16 samples only, and adds them without a denoiser."""
    best = json.loads((out / "best.json").read_text()) if (out / "best.json").exists() else {}
    order = arms(c, name)
    order = order[turn % len(order):] + order[:turn % len(order)]
    for key, arm in order:
        a = arm(c, name, scene, out, key.split("-")[-1])
        a.open()
        ask, _ = a.picture(str(out / f"{key}-e"), "png")
        ask_for = {m: (m, 16) for m in ("raw",) * scene["short"] + ("dn", "dn1", "dn3", "filter") if m in a.modes()}
        if not scene["short"]:
            ask_for["equal"] = best.get(key, ("dn", 0))
        for label, (mode, n) in ask_for.items():
            if not n or log.has(step="edit", engine=key, round=turn, label=label, kind=EDITS[-1]):
                continue
            for kind in EDITS:
                if key == "cycles":
                    a.open()            # the worker applies an edit once, so start from the plain scene
                elif key == "bloodshot":
                    a.edit(None)
                else:
                    a.open()
                a.render(ask, mode, n, 1)
                a.render(ask, mode, n, 2)
                e = a.edit(kind)
                r = a.render(ask, mode, n, 2)
                log.add(step="edit", engine=key, round=turn, label=label, kind=kind, mode=mode, n=n, change=e["seconds"],
                        render=r["seconds"], seconds=e["seconds"] + r["seconds"], detail=detail(r))
        a.s.close()


def main():
    c = settings.load(sys.argv[1])
    name, step = sys.argv[2:4]
    turn = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    scene = dict(scenes.load(name), short=name in c["short"])
    out = Path(c["out"]) / name
    out.mkdir(parents=True, exist_ok=True)
    log = Log(out)
    if step == "ref":
        reference(c, name, scene, out, log)
    elif step == "error":
        errors(c, name, scene, out, log)
    elif step == "time":
        timing(c, name, scene, out, log, turn)
    elif step == "start":           # program start to first picture alone, to repeat it
        timing(c, name, scene, out, log, turn, start_only=True)
    elif step == "edit":
        edits(c, name, scene, out, log, turn)
    else:
        raise SystemExit(step)


if __name__ == "__main__":
    main()
