"""Error and time to equal error: score.py CONFIG.json SCENE ... -> OUT/SCENE/score.json, best.json and a printed summary."""
import json
import math
import sys
from pathlib import Path
from statistics import median

import numpy as np

import exr
import settings

RAW, CLEAN = (.10, .05, .03), (.03, .02, .01)
DENOISED = ("dn", "dn1", "dn3", "odn", "filter", "risdn", "risdn3", "risfilter")
DEFAULTS = ("path", "final", "previs", "default")


def display(x, gain):
    x = np.maximum(x * gain, 0)
    x = x / (1 + x)
    return np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - .055)


def rms(a):
    return float(np.sqrt(np.mean(np.square(a, dtype=np.float64))))


def crossing(points, target):
    """(n, seconds, error) sorted by time -> seconds where the error falls to the target, interpolated on log axes."""
    p = sorted(points, key=lambda q: q[1])
    if not p:
        return None
    if p[0][2] <= target:
        return dict(seconds=p[0][1], n=p[0][0], bound="<=")
    for a, b in zip(p, p[1:]):
        if b[2] <= target < a[2]:
            k = math.log(target / a[2]) / math.log(b[2] / a[2])
            return dict(seconds=a[1] * (b[1] / a[1]) ** k, n=b[0], bound="")
    return dict(seconds=p[-1][1], n=p[-1][0], bound=">", error=p[-1][2])


def score(folder):
    rows = [json.loads(x) for x in open(folder / "rows.jsonl")]
    engines = sorted({r["engine"] for r in rows if r["step"] == "ref"})
    refs, res = {}, dict(references={}, engines={})
    for e in engines:
        parts = {}
        for r in rows:
            if r["step"] == "ref" and r["engine"] == e:
                parts.setdefault(r["seed"], []).append(exr.read(folder / r["file"]))
        refs[e] = [np.mean(p, 0) for _, p in sorted(parts.items())]
    first = next(k for k in refs if k.startswith("vork"))
    lum = np.mean(refs[first], 0).mean(-1)
    gain = .35 / float(np.median(lum[lum > 1e-5]))
    whole = {e: display(np.mean(p, 0), gain) for e, p in refs.items()}
    size = {e: rms(w) for e, w in whole.items()}
    split = {}
    for e, p in refs.items():
        h = len(p) // 2
        split[e] = rms(display(np.mean(p[:h], 0), gain) - display(np.mean(p[h:], 0), gain)) / 2 / size[e]
        res["references"][e] = dict(own_error=split[e])
    for a in engines:
        for b in engines:
            if a < b:
                gap = math.sqrt(max(0, (rms(whole[a] - whole[b]) / size[b]) ** 2 - split[a] ** 2 - split[b] ** 2))
                mean = (np.mean(refs[a], (0, 1, 2)) / np.mean(refs[b], (0, 1, 2))).tolist()
                res["references"][f"{a} / {b}"] = dict(difference=gap, mean_ratio=mean)
    for e in engines:
        o = res["engines"][e] = dict(error={}, seconds={}, spread={}, reach={})
        for r in rows:
            if r["engine"] == e and r["step"] == "error":
                p = exr.read(folder / r["file"])
                x = math.sqrt(max((rms(display(p, gain) - whole[e]) / size[e]) ** 2 - split[e] ** 2, 1e-10))
                o["error"].setdefault(r["mode"], {}).setdefault(str(r["n"]), []).append(x)
            if r["engine"] == e and r["step"] == "time":
                o["seconds"].setdefault(r["mode"], {}).setdefault(str(r["n"]), []).append(r["seconds"])
        save = [r["seconds"] for r in rows if r["engine"] == e and r["step"] == "exr"]
        if save:
            o["exr"] = dict(median=median(save), spread=[min(save), max(save)])
        o["spread"] = {m: {n: [min(t), max(t)] for n, t in q.items()} for m, q in o["seconds"].items()}
        o["error"] = {m: {n: median(x) for n, x in q.items()} for m, q in o["error"].items()}
        o["seconds"] = {m: {n: median(t) for n, t in q.items()} for m, q in o["seconds"].items()}
        for m, q in o["error"].items():
            pts = [(float(n), o["seconds"][m][n], x) for n, x in q.items() if n in o["seconds"].get(m, {})]
            for t in CLEAN if m in DENOISED + DEFAULTS else RAW:
                o["reach"].setdefault(m, {})[str(t)] = crossing(pts, t)
    (folder / "score.json").write_text(json.dumps(res, indent=1))
    best = {}
    for e, o in res["engines"].items():
        for t in CLEAN[::-1]:
            q = [(x[str(t)]["seconds"], m, x[str(t)]["n"]) for m, x in o["reach"].items() if m in DENOISED
                 and x.get(str(t)) and x[str(t)]["bound"] != ">"]
            if q and e not in best:
                _, m, n = min(q)
                best[e] = (m, int(n) if n >= 1 else n)
    (folder / "best.json").write_text(json.dumps(best))
    return res


def show(name, res):
    print(f"== {name}")
    for k, r in res["references"].items():
        print("  ", k, {a: (round(b, 4) if isinstance(b, float) else [round(c, 4) for c in b]) for a, b in r.items()})
    for e, o in res["engines"].items():
        m = next((k for k in ("dn3", "dn", "filter") if "16" in o["seconds"].get(k, {})), None)
        if "exr" in o and m:
            print(f"   {e:10s} {m} at 16 samples: saved as PNG {o['seconds'][m]['16']:.3f}s, as EXR {o['exr']['median']:.3f}s")
        for m, q in o["error"].items():
            t = o["seconds"].get(m, {})
            print(f"   {e:10s} {m:7s}", " ".join(f"{n}:{t.get(n, float('nan')):.2f}s/{100 * x:.1f}%" for n, x in q.items()))
            print(" " * 22, " ".join(f"{100 * float(k):g}%:{c['bound']}{c['seconds']:.2f}s" for k, c in o["reach"].get(m, {}).items() if c))


if __name__ == "__main__":
    for name in sys.argv[2:]:
        show(name, score(Path(settings.load(sys.argv[1])["out"]) / name))
