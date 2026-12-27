"""What does each engine really run on here? check_linux.py CONFIG.json [scene ...]

Versions and checksums, then one small and one longer picture per scene and engine with the engine's own log lines,
the GPU's utilisation and the processor cores in use. No benchmark timing. Writes OUT/check/check.json; ends with 1 when a
scene does not render or Bloodshot does not say where it traced. A fall back to the processor is a result, not a failure:
it stands in path and modes with the reason Bloodshot gives.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import numpy as np

import exr
import scenes
import settings
from engines import Bloodshot, Cycles, Vork

ASK = "name,driver_version,utilization.gpu,memory.used,clocks.gr,clocks_event_reasons.active"


def smi(q=ASK):
    r = subprocess.run(["nvidia-smi", f"--query-gpu={q}", "--format=csv,noheader,nounits"], capture_output=True, text=True, check=True)
    return [x.strip() for x in r.stdout.strip().split(",")]


def children(pid):
    todo, seen = [pid], []
    while todo:
        p = todo.pop()
        seen.append(p)
        try:
            todo += [int(k) for t in Path(f"/proc/{p}/task").iterdir() for k in (t / "children").read_text().split()]
        except OSError:
            pass
    return seen


def cpu(pid):
    t = 0
    for p in children(pid):
        try:
            f = Path(f"/proc/{p}/stat").read_text().rsplit(")", 1)[1].split()
            t += int(f[11]) + int(f[12])
        except OSError:
            pass
    return t / os.sysconf("SC_CLK_TCK")


class Watch:
    """GPU utilisation and processor cores in use while a picture renders."""
    def __init__(self, pid):
        self.pid, self.use, self.on = pid, [], True

    def __enter__(self):
        self.c, self.t = cpu(self.pid), time.monotonic()
        self.thread = threading.Thread(target=self.poll)
        self.thread.start()
        return self

    def poll(self):
        while self.on:
            self.use.append(tuple(int(x) for x in smi("utilization.gpu,memory.used")))
            time.sleep(.05)

    def __exit__(self, *_):
        self.cores = (cpu(self.pid) - self.c) / (time.monotonic() - self.t)
        self.on = False
        self.thread.join()

    def row(self):
        u = [a for a, _ in self.use]
        return dict(gpu_percent_max=max(u), gpu_percent_mean=round(sum(u) / len(u)), gpu_mib=max(b for _, b in self.use), cores=round(self.cores, 1))


def look(path):
    x = exr.read(path)
    return dict(finite=bool(np.isfinite(x).all()), mean=[round(float(k), 4) for k in x.mean((0, 1))], black=round(float((x.max(-1) <= 0).mean()), 4))


def lines(log, *patterns):
    seen = []
    for x in log.read_text(errors="replace").splitlines():
        x = x.strip()[:400]
        if any(re.search(p, x) for p in patterns) and x not in seen:
            seen.append(x)
    return seen


def vork(c, name, s, out, label, long):
    log = out / f"{name}-vork-{label}.log"
    log.unlink(missing_ok=True)
    with Vork(c["vork"][label], c["home"], log) as v:
        v.open(Path(c["work"]) / name / "scene.json")
        v.render(out / f"{name}-vork-{label}.%06d.exr", samples=16, denoise=False)
        with Watch(v.proc.pid) as w:
            r = v.render(out / f"{name}-vork-{label}.%06d.exr", samples=long, denoise=False)
        (out / f"{name}-vork-{label}.reply.json").write_text(json.dumps(dict(hello=v.hello, reply=r), indent=1))
    t = json.loads((out / f"{name}-vork-{label}.exr.timings.json").read_text())
    spans = dict(k for f in t["samples"] for k in f["gpu_spans_ms"])
    proof = [f"timings.json: backend {t['backend']}, device {t['device']}, GPU span 'acceleration structures' {spans.get('acceleration structures')} ms"]
    return dict(proof=proof, warnings=r["result"].get("warnings"), **w.row(), **look(out / f"{name}-vork-{label}.000000.exr"))


def bloodshot(c, name, s, out, long):
    log = out / f"{name}-bloodshot.log"
    log.unlink(missing_ok=True)
    with Bloodshot(c["bloodshot"], f"bb_{name}", c["home"], log, c["box"], BLOODSHOT_GPU_INFO=1) as b:
        b.set(spp=16, bounces=s["bounces"] + 1)
        b.render(out / f"{name}-bloodshot.exr")
        b.set(spp=long)
        with Watch(b.proc.pid) as w:
            b.render(out / f"{name}-bloodshot.exr")
        # every setting measure.py uses has to stay on the same path
        modes = {}
        for k, q in dict(filter=dict(passes=3), candidates=dict(candidates=8), candidates_filter=dict(candidates=8, passes=3), reference=dict(firefly=0.)).items():
            b.set(**{**dict(spp=16, candidates=0, passes=0, firefly=18.), **q})
            b.log.flush()
            n = log.stat().st_size
            b.render(out / f"{name}-bloodshot-{k}.exr")
            new = [x[:200] for x in log.read_text(errors="replace")[n:].splitlines() if x.startswith("trace:")]
            modes[k] = "GPU" if new and all("trace: wgpu" in x for x in new) else new or "no trace line"
    proof = lines(log, r"^(compute|trace|wgpu)[: ]")
    path = "CPU" if any(x.startswith("trace: CPU") or "falling back" in x for x in proof) else "GPU" if any("trace: wgpu" in x for x in proof) else "unknown"
    return dict(path=path, modes=modes, proof=proof, **w.row(), **look(out / f"{name}-bloodshot.exr"))


def cycles(c, name, s, out, long):
    log = out / f"{name}-cycles.log"
    log.unlink(missing_ok=True)
    b = s["bounces"]
    with Cycles(c["blender"], c["device"], c["home"], log, ("--log", "cycles", "--log-level", "debug")) as k:
        used = k.load(Path(c["work"]) / name / "neutral.json")["devices"]
        k.set(max_bounces=b, diffuse_bounces=b, glossy_bounces=b, transmission_bounces=b, use_adaptive_sampling=False, use_denoising=False, samples=16)
        k.render(out / f"{name}-cycles.exr", depth="32")
        k.set(samples=long)
        with Watch(k.proc.pid) as w:
            k.render(out / f"{name}-cycles.exr", depth="32")
        version = f"{k.hello['version']} {k.hello['build']}"
    return dict(version=version, devices=used, proof=lines(log, r"Path tracing on|kernel_optix|Use Denoising|sm_\d+-rtc|ERROR"), **w.row(), **look(out / f"{name}-cycles.exr"))


def main():
    c = settings.load(sys.argv[1])
    names = sys.argv[2:] or c["scenes"]
    out = Path(c["out"]) / "check"
    out.mkdir(parents=True, exist_ok=True)
    rows = dict(when=time.strftime("%Y-%m-%d %H:%M:%SZ", time.gmtime()), gpu=dict(zip(ASK.split(","), smi())), engines={}, scenes={})
    rows["processor"] = next(x.split(":")[1].strip() for x in open("/proc/cpuinfo") if x.startswith("model name")) + f", {os.cpu_count()} threads"
    others = subprocess.run(["nvidia-smi", "--query-compute-apps=pid,name", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
    rows["others_on_gpu"] = others
    sha = lambda p: hashlib.sha256(Path(p).resolve().read_bytes()).hexdigest()
    for k, p in c["vork"].items():
        rows["engines"][f"vork-{k}"] = dict(version=subprocess.run([p, "--version"], capture_output=True, text=True).stdout.strip(), sha256=sha(p))
    repo = Path(c["bloodshot"])
    rows["engines"]["bloodshot"] = dict(commit=(repo / ".git/HEAD").read_text().strip(), toolchain=[p.name for p in (repo / ".toolchain").glob("blood-*")],
                                        films={n: sha(repo / f"target/bb_{n}") for n in names if (repo / f"target/bb_{n}").exists()})
    print(json.dumps(rows, indent=1), flush=True)
    bad = 0
    for name in names:
        s = scenes.load(name)
        q = rows["scenes"][name] = {}
        jobs = [(f"vork-{k}", lambda k=k: vork(c, name, s, out, k, 256)) for k in c["vork"]]
        jobs += [("bloodshot", lambda: bloodshot(c, name, s, out, 256)), ("cycles", lambda: cycles(c, name, s, out, 256))]
        for engine, job in jobs:
            try:
                r = q[engine] = job()
                ok = r["finite"] and r["black"] < .9 and r.get("path", "GPU") != "unknown"
            except Exception as e:
                r, ok = dict(error=str(e)[:1500]), False
                q[engine] = r
            r["ok"] = ok
            bad += not ok
            print(name, engine, json.dumps(r), flush=True)
            (out / "check.json").write_text(json.dumps(rows, indent=1))
    raise SystemExit(1 if bad else 0)


if __name__ == "__main__":
    main()
