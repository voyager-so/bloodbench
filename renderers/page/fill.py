"""Build the comparison page from the measured rows.

fill.py [--run FOLDER] [--out DIR] [--code FILE] [--repository URL] [--strict]

A run is a folder in ../results with versions.json and one folder per machine, m4 and l4. Without arguments the page shows the newest run
and is written to ../../docs/index.html. It needs only Python. The versions on the page all come from versions.json.
Every number on the page is calculated here from SCENE/rows.jsonl and SCENE/score.json, as measure.py and score.py write
them; the only exceptions are numbers inside texts.json and template.html, which were written by hand. The times to a target are
calculated twice, here and in score.py, and have to agree. check.json in the L4 folder says where Bloodshot traced.

The pictures in docs/pictures stay as they are when the EXR files are not beside the rows. When they are, the pictures are
drawn again; that needs numpy, Pillow and OpenEXR.

scenes.json describes the scenes. The key is the folder's name, and the order in the file is the order on the page.
- group: "large", "small", or "size" for a scene that only stands in a table under the one named in "beside"
- short: the name in the first table and the charts, if that is not the title
- title, about (its description), alt (for its pictures), bounces
- start_differs: a note at Bloodshot's program start, if that is not comparable
- many_lamps: 16 lamps or more. Bloodshot's numbers stay off the page until its setting for many lamps is measured there
- missing: the reason why a scene has no results, as one text or per machine
- listed: the date on which the scene and its settings were written down before its first timing, if they were
- notes: a text below one time, shown only while that time still reads the same. With "row": "edit" it stands at the small
  edits, while the change alone takes that time
- unsure: a sample count of an engine whose times are not given, because it was timed once and not reliably
- two: a machine where a scene compares only vork and Cycles, with the text for Bloodshot's cells. Such a scene is not
  counted in "how often fastest"

texts.json holds the hand-written parts: "short", "liked", and "wins" with one text per scene. An empty text is left out of
the page and named in the terminal. --strict ends with 1 while anything is missing.
"""
import argparse
import html
import json
import math
import re
import time
from pathlib import Path
from statistics import median

HERE = Path(__file__).resolve().parent
REPOSITORY = "https://github.com/voyager-so/bloodbench"        # where the links to scripts and results go
SCENES = json.loads((HERE / "scenes.json").read_text())
CODE = ("spheres", "room", "lamps", "grid100k", "walk")         # the scenes whose code was counted
RUNS = sorted(p.parent for p in (HERE.parent / "results").glob("*/versions.json"))
ARGS = argparse.ArgumentParser()
ARGS.add_argument("--run", type=Path, default=RUNS[-1] if RUNS else None)
RUN = ARGS.parse_known_args()[0].run
VERSIONS = json.loads((RUN / "versions.json").read_text())
VORK, BLOOD, CYCLES = f"vork-{VERSIONS['vork']['version']}", "bloodshot", "cycles"      # their names in the rows
CPU = "bloodshot on the CPU"        # a column of its own
SHORT = {VORK: "vork", BLOOD: "Bloodshot", CYCLES: "Cycles"}       # in sentences
NAMES = {e: f"{n} {VERSIONS[n.lower()]['version']}" for e, n in SHORT.items()}      # in tables and charts
CLEAN = ("dn", "dn1", "dn3", "odn", "filter", "misdn", "risdn", "risdn3", "risfilter")
RAW = ("raw", "mis", "ris")
SHARED = "8 shared light candidates"        # what Bloodshot's setting for many lamps is called
ONE, THREE = {BLOOD: "dn", CYCLES: "dn1"}, {VORK: "dn", BLOOD: "dn3", CYCLES: "dn"}     # passes of Open Image Denoise
DEFAULT = {VORK: "final", BLOOD: "default", CYCLES: "default"}
KINDS = dict(material="material", camera="camera", geometry="object")
CODE_TITLE = dict(walk="Walk")
missing = []
planned = []


def miss(text):
    if text not in missing:
        missing.append(text)


def join(x):
    return x[0] if len(x) == 1 else ", ".join(x[:-1]) + " and " + x[-1]


def title(k):
    return SCENES[k]["title"]


def brief(k):
    return SCENES[k].get("short", title(k))


# ---- numbers

def crossing(o, mode, target):
    """Time to the target as score.py works it out, with the same sum for the fastest and slowest runs."""
    sec, spread = o["seconds"].get(mode, {}), o["spread"].get(mode, {})
    p = sorted((sec[n], x, n, *spread[n]) for n, x in o["error"].get(mode, {}).items() if n in sec)
    if not p:
        return None
    t, x, n, lo, hi = p[0]
    if x <= target:
        return dict(bound="<=", seconds=t, lo=lo, hi=hi, n=(n,), error=x)
    for a, b in zip(p, p[1:]):
        if b[1] <= target < a[1]:
            k = math.log(target / a[1]) / math.log(b[1] / a[1])
            t, lo, hi = (a[i] * (b[i] / a[i]) ** k for i in (0, 3, 4))
            return dict(bound="", seconds=t, lo=lo, hi=hi, n=(a[2], b[2]), error=target)
    t, x, n, lo, hi = p[-1]
    return dict(bound=">", seconds=t, lo=lo, hi=hi, n=(n,), error=x)


def left(x, target):
    """An error above the target, with enough digits to show that it is above."""
    return f"{100 * x:.2f}%" if error(x) == percent(target) else error(x)


def best(o, modes, target, where):
    """The quickest setting that reaches the target; if none does, the one that ended closest to it."""
    found = []
    for m in modes:
        c = crossing(o, m, target)
        if not c:
            continue
        old = o.get("reach", {}).get(m, {}).get(str(target))
        if not old or old["bound"] != c["bound"] or abs(old["seconds"] - c["seconds"]) > 1e-6 * c["seconds"]:
            raise SystemExit(f"{where} {m} {target}: score.json says {old}, this script {c}. Has score.py changed?")
        found.append(dict(c, mode=m))
    reached = [c for c in found if c["bound"] != ">"]
    return min(reached, key=lambda c: c["seconds"]) if reached else min(found, key=lambda c: c["error"]) if found else None


def line(points):
    """Fixed cost, cost per sample and the largest miss of the line through (samples, seconds), by relative error."""
    if len(points) < 3:
        return None
    w = [1 / t ** 2 for _, t in points]
    s, sx, sy, sxx, sxy = (sum(k * f(n, t) for k, (n, t) in zip(w, points)) for f in (
        lambda n, t: 1, lambda n, t: n, lambda n, t: t, lambda n, t: n * n, lambda n, t: n * t))
    b = (s * sxy - sx * sy) / (s * sxx - sx * sx)
    a = (sy - b * sx) / s
    return a, b, max(abs(a + b * n - t) / t for n, t in points)


def seconds(x):
    return f"{x:.0f}" if x >= 100 else f"{x:.1f}" if x >= 10 else f"{x:.2f}" if x >= .1 else f"{x:.3f}"


def percent(x):
    return f"{100 * x:.1f}%" if x < .1 else f"{100 * x:.0f}%"


def light(ratio):
    x = f"{100 * (ratio - 1):+.1f}%"
    return "equal" if float(x[:-1]) == 0 else x.replace("-", "−")


def error(x):
    """Errors below 0.6% are smaller than the converged picture's own noise allows to tell apart."""
    return "under 0.6%" if x < .006 else percent(x)


def time_cell(mid, lo, hi, note="", bound=""):
    sign = {"": "", ">": "&gt; ", "<=": "≤ "}[bound]
    span = "one run" if lo == hi else f"{seconds(lo)} to {seconds(hi)} s"
    return f"<b>{sign}{seconds(mid)} s</b><small class=range>{span}</small>" + (f"<small>{note}</small>" if note else "")


def of(rows, rounds=0, note=""):
    t, runs = [r["seconds"] for r in rows], len({r["round"] for r in rows})
    return time_cell(median(t), min(t), max(t), note or (f"{runs} round{'s' * (runs > 1)}" if runs < rounds else ""))


def setting(engine, mode, n, oidn=True):
    """What a setting is called on the page."""
    if mode == "default":
        return "defaults: 32 samples, 8 bounces, no denoiser" if engine == BLOOD else "factory settings: up to 4,096 samples, noise threshold 0.01, Open Image Denoise on the CPU"
    if mode in ("path", "final", "previs"):
        return f"std/{mode} as shipped" + ("" if mode == "path" else ", a faster, approximate renderer")
    if mode in RAW:
        how = ["no denoiser"]
    elif mode in ("filter", "risfilter"):
        how = ["own filter" + ("" if oidn else " on the CPU")]
    elif mode == "odn":
        how = ["OptiX denoiser"]
    else:
        how = ["Open Image Denoise, " + ("1 pass" if mode in (ONE.get(engine), "risdn") else "3 passes")]
    if mode in ("mis", "misdn"):
        how.append("lamps with multiple importance sampling")
    if mode.startswith("ris"):
        how.append(SHARED)
    v = [f"{float(k):g}" for k in n]
    how.append(" to ".join(v) + (" sample" if v == ["1"] else " samples"))
    return ", ".join(how)


class Scene:
    def __init__(self, folder, machine):
        self.folder, self.machine, self.ok = folder, machine, False
        a, b = folder / "score.json", folder / "rows.jsonl"
        if not (a.exists() and b.exists()):
            planned.append((machine, folder.name))
            return
        try:
            self.score = json.loads(a.read_text())
            self.rows = [json.loads(x) for x in open(b) if x.strip()]
        except json.JSONDecodeError:
            miss(f"{machine}: {folder.name} is not completely copied")
            return
        # first pictures without a mode are older ones, with one denoiser pass in Bloodshot and three in the others
        self.rows = [r for r in self.rows if r["step"] != "first" or r.get("mode")]
        # a repeated start or edit replaces the older one of the same round
        last = {}
        for r in self.rows:
            if r["step"] in ("first", "edit"):
                last[tuple(r.get(k) for k in ("step", "engine", "round", "label", "kind"))] = r
        self.rows = [r for r in self.rows if r["step"] not in ("first", "edit")] + list(last.values())
        late = max((r["when"] for r in self.rows if r["step"] in ("ref", "error", "time")), default=0)
        if late > a.stat().st_mtime + 1:
            miss(f"{machine}: {folder.name}/score.json is older than its rows, run score.py again")
        if any(r.get("mode") == "adn" for r in self.rows):
            miss(f"{machine}: {folder.name} has rows with old modes (adn); are its other rows measured without limits on bright samples?")
        # the short mode leaves out the defaults, the edits and all but one run at 256 samples
        self.quick = not any(m in o["error"] for e, o in self.score["engines"].items() for m in (DEFAULT.get(e),))
        self.ok = True

    def engine(self, e):
        return self.score["engines"].get(e) if self.ok else None

    def pick(self, **q):
        return [r for r in self.rows if all(r.get(k) == v for k, v in q.items())] if self.ok else []

    def gap(self, a, b):
        r = self.score["references"]
        return r.get(f"{a} / {b}") or r.get(f"{b} / {a}")

    def disagree(self, limit):
        """The protocol's note beside a time: whose converged picture is off by more than the target in use."""
        e, span = self.off(limit)
        return (f"<small>{SHORT[e]}’s converged picture differs from the other two by {span}</small>" if e
                else f"<small>The converged pictures differ by up to {span}</small>" if span else "")

    def off(self, limit):
        """(the engine that is off, by how much); the engine is None when it is not a single one."""
        if not self.ok:
            return None, ""
        on = [e for e in (VORK, BLOOD, CYCLES) if e in self.score["references"]]
        d = {(a, b): g["difference"] for i, a in enumerate(on) for b in on[i + 1:] if (g := self.gap(a, b))}
        if not d or max(d.values()) <= limit:
            return None, ""
        for e in on:
            mine, rest = [x for k, x in d.items() if e in k], [x for k, x in d.items() if e not in k]
            if len(on) == 3 and min(mine) > limit and max(rest) <= limit:
                span = percent(min(mine)) + (f" to {percent(max(mine))}" if percent(min(mine)) != percent(max(mine)) else "")
                return e, span
        return None, percent(max(d.values()))


# ---- tables

NOT = '<span class="none">not measured</span>'
WAIT = '<span class="none">being measured again with its setting for many lamps</span>'
ALONE = '<span class="none">not compared: its denoiser here runs on the CPU</span>'


class Table:
    """All results of one machine."""
    def __init__(self, machine, folder, engines, oidn):
        self.machine, self.engines, self.oidn = machine, engines, oidn
        self.scenes = {k: q for k in SCENES if (q := Scene(folder / k, machine)).ok}
        self.two = {k: f'<span class="none">{html.escape(SCENES[k]["two"][machine], quote=False)}</span>' for k in self.scenes if machine in SCENES[k].get("two", {})}
        for k in self.two:
            s = self.scenes[k]
            s.rows = [r for r in s.rows if r.get("engine") != BLOOD]
            s.score["engines"].pop(BLOOD, None)
            s.score["references"] = {x: y for x, y in s.score["references"].items() if BLOOD not in x.split(" / ")}
        self.unsure = {k: SCENES[k]["unsure"][machine] for k in self.scenes if machine in SCENES[k].get("unsure", {})}
        for k, x in self.unsure.items():
            for e, y in x.items():
                o = self.scenes[k].engine(e)
                for m in list(o["seconds"]):
                    o["seconds"][m].pop(y["samples"], None)
                    o["spread"][m].pop(y["samples"], None)
                    o["reach"][m] = {t: crossing(o, m, float(t)) for t in o["reach"].get(m, {})}
        self.rounds = max((len({r["round"] for r in s.pick(step="time")}) for s in self.scenes.values()), default=0)
        f = folder / "check.json"
        check = json.loads(f.read_text()) if f.exists() else {}
        self.check, self.processor = check.get("scenes", {}), re.sub(r" \d+-Core| Processor|\([RT]M?\)", "", check.get("processor", ""))
        for k in self.scenes if not oidn else ():
            if k in self.two:
                continue
            b = self.check.get(k, {}).get(BLOOD, {})
            if b.get("path") not in ("CPU", "GPU"):
                miss(f"{machine}: check.json does not say where Bloodshot traced {k}; the page treats it as the GPU")
            off = [m for m, x in b.get("modes", {}).items() if x != "GPU" and m in ("filter", "reference", *(["candidates"] if SCENES[k].get("many_lamps") else []))]
            if off and not self.cpu(k):
                miss(f"{machine}: Bloodshot left the GPU in {k} for {', '.join(off)}; say so on the page")
        for e in {e for s in self.scenes.values() for e in s.score["engines"]} - set(NAMES):
            miss(f"{machine}: unknown engine {e} is left out")
        for k in self.scenes:
            if self.waiting(k):
                miss(f"{machine}: {k}: Bloodshot's setting for many lamps is not completely measured, its cells say so")

    def has(self, group):
        return [k for k in self.scenes if SCENES[k]["group"] == group]

    def waiting(self, scene):
        """Bloodshot's setting for many lamps is not there yet, in all of its modes and as many rounds as without it."""
        s = self.scenes[scene]
        o = s.engine(BLOOD)
        if not SCENES[scene].get("many_lamps") or not o:
            return False
        rounds = lambda m: len({r["round"] for r in s.pick(step="time", engine=BLOOD, mode=m)})
        return any(set(o["seconds"].get(m, {})) != set(o["seconds"]["raw"]) or set(o["error"].get(m, {})) != set(o["error"]["raw"]) or rounds(m) < rounds("raw")
                   for m in (("ris", "risdn", "risdn3") if self.oidn else ("ris",)))

    def edits(self, scene):
        """Whether every engine has all small edits of a scene; until then it has no rows for them."""
        s = self.scenes[scene]
        have = [bool(s.pick(step="edit", engine=e, label=m, kind=kind)) for e in self.engines if s.engine(e) for kind in KINDS
                for m in ([self.three(e)] + (["raw"] if s.quick else []))]
        if any(have) and not all(have):
            miss(f"{self.machine}: {scene}, small edits are not complete, their rows are left out")
        return bool(have) and all(have)

    def cpu(self, scene):
        return scene not in self.two and self.check.get(scene, {}).get(BLOOD, {}).get("path") == "CPU"

    def name(self, e, mode, n):
        return setting(e, mode, n, self.oidn)

    def own_filter(self, e):
        """Outside macOS Bloodshot has only its own filter, which runs on the CPU."""
        return e == BLOOD and not self.oidn

    def three(self, e):
        """The denoised setting for first pictures and edits: 3 passes, or its own filter where Bloodshot has nothing else."""
        return "filter" if self.own_filter(e) else THREE[e]

    # ---- cells: (scene, engine, its scores) -> html, or None when there is nothing

    def reach(self, k, e, modes, target, series=()):
        """The quickest way to the target; within a series only settings that every size was measured with."""
        o = self.scenes[k].engine(e)
        for x in series:
            other = self.scenes[x].engine(e)
            modes = [m for m in modes if not other or m in other["error"]]
        return best(o, modes, target, f"{k} {e}") if o else None

    def to(self, target, modes, series=()):
        def cell(s, e, o):
            k = s.folder.name
            c = self.reach(k, e, modes, target, series)
            if not c:
                return None
            if c["bound"] == ">" and e in self.unsure.get(k, {}):
                y = self.unsure[k][e]
                x = min(o["error"][m][y["samples"]] for m in modes if y["samples"] in o["error"].get(m, {}))
                return (f'<span class="none">{"not reached" if x > target else "reached, no time given"}</span>'
                        f'<small>{percent(x)} error at {y["samples"]} samples. No time given: {y["text"]}</small>')
            note = lambda c: (f"still {left(c['error'], target)}: " if c["bound"] == ">" else "") + self.name(e, c["mode"], c["n"])
            out = time_cell(c["seconds"], c["lo"], c["hi"], note(c), c["bound"])
            for x in SCENES[k].get("notes", ()):
                if (x["machine"], x["engine"], x.get("target")) == (self.machine, e, target) and x["mode"] in modes:
                    if x["mode"] == c["mode"] and x["seconds"] == seconds(c["seconds"]):
                        out += f"<small>{html.escape(x['text'], quote=False)}</small>"
                    else:
                        miss(f"scenes.json: the note for {k}, {e}, {100 * target:g}% error does not fit the new time and is left off")
            if e != BLOOD or not SCENES[k].get("many_lamps"):
                return out
            # with many lamps both of its settings are shown, and the quicker one is its result
            shared = c["mode"].startswith("ris")
            d = self.reach(k, e, [m for m in modes if m.startswith("ris") != shared], target, series)
            if not d:
                return out
            sign = {"": "", ">": "&gt; ", "<=": "≤ "}[d["bound"]]
            span = "one run" if d["lo"] == d["hi"] else f"{seconds(d['lo'])} to {seconds(d['hi'])} s"
            return (out + f"<small><strong>This one counts</strong>, {'with' if shared else 'without'} shared light candidates</small>"
                    + f"<small class=\"other\">{'Without' if shared else 'With'} them: {sign}{seconds(d['seconds'])} s ({span}), {note(d)}</small>")
        return cell

    def cost(self, e, o, mode="raw"):
        return line([(float(n), t) for n, t in o["seconds"].get(mode, {}).items()])

    def fastest(self, s, e, o):
        q = [(t, m, n) for m in CLEAN for n, t in o["seconds"].get(m, {}).items() if o["error"].get(m, {}).get(n, 1) < .03]
        if not q:
            return '<span class="none">none under 3%</span>' if any(m in o["error"] for m in CLEAN) else None
        t, m, n = min(q)
        note = f"{error(o['error'][m][n])} error: {self.name(e, m, (n,))}"
        if n == min(o["error"][m], key=float):
            fit = self.cost(e, o)
            note += ". Lowest setting" + (", mostly fixed cost" if fit and fit[1] * float(n) < t / 2 else "")
        return time_cell(t, *o["spread"][m][n], note)

    def following(self, one):
        def cell(s, e, o):
            m = ONE.get(e) if one else self.three(e)
            if not m or one and self.own_filter(e):
                return '<span class="none">no such setting</span>'
            t, x = o["seconds"].get(m, {}).get("16"), o["error"].get(m, {}).get("16")
            u, y = (o[f].get("ris" + m, {}).get("16") for f in ("seconds", "error"))         # Bloodshot with its setting for many lamps
            return t and x is not None and time_cell(t, *o["spread"][m]["16"], f"{error(x)} error" + (", own filter" if m == "filter" else "")) + (
                f"<small>{seconds(u)} s, {error(y)} error with {SHARED}</small>" if u and y is not None else "")
        return cell

    def fixed(self, s, e, o):
        fit = self.cost(e, o)
        if not fit:
            return None
        a, b, off = fit
        each = lambda b: f"{1000 * b:.0f}" if b >= .01 else f"{1000 * b:.1f}"
        many = self.cost(e, o, "ris")
        return f"<b>about {seconds(max(a, 0))} s</b><small>plus {each(b)} ms per sample</small>" + (
            f"<small>about {seconds(max(many[0], 0))} s plus {each(many[1])} ms with {SHARED}</small>" if many else "") + (f"<small>the line misses a time by {percent(off)}</small>" if off > .1 else "")

    def first(self, s, e, o):
        q = s.pick(step="first", engine=e, mode=self.three(e))
        note = SCENES[s.folder.name].get("start_differs", "") if e == BLOOD else ""
        return q and of(q, self.rounds, note or ("own filter" if self.three(e) == "filter" else ""))

    def loading(self, s, e, o):
        """First picture minus next picture with the same setting; a filter on the CPU is in both and cancels out."""
        m = self.three(e)
        q, n = [r["seconds"] for r in s.pick(step="first", engine=e, mode=m)], o["seconds"].get(m, {}).get("16")
        if not q or not n:
            return None
        lo, hi = o["spread"][m]["16"]
        return time_cell(median(q) - n, min(q) - hi, max(q) - lo, SCENES[s.folder.name].get("start_differs", "") if e == BLOOD else "")

    def edit(self, kind):
        def cell(s, e, o):
            alone = self.own_filter(e) and not self.cpu(s.folder.name)
            q, raw = ([r for r in s.pick(step="edit", engine=e, label=m, kind=kind)] for m in (self.three(e), "raw"))
            t = [r["seconds"] for r in raw]
            note = ""
            for x in SCENES[s.folder.name].get("notes", ()):
                if (x["machine"], x["engine"], x.get("row")) == (self.machine, e, "edit") and q:
                    if x["seconds"] == seconds(median(r["change"] for r in q)):
                        note += f"<small>{html.escape(x['text'], quote=False)}</small>"
                    else:
                        miss(f"scenes.json: the note for the edits of {s.folder.name}, {e} does not fit the new time and is left off")
            return (ALONE if alone else of(q, self.rounds) if q else NOT) + (
                f"<small>{seconds(median(t))} s without denoiser ({seconds(min(t))} to {seconds(max(t))} s)</small>" if t else "") + note if q or raw else None
        return cell

    def defaults(self, s, e, o):
        def one(m):
            t, x = o["seconds"].get(m, {}).get("0"), o["error"].get(m, {}).get("0")
            return t and x is not None and (t, *o["spread"][m]["0"], f"{error(x)} error: {self.name(e, m, (0,))}")
        q = one(DEFAULT[e])
        p = one("path") if e == VORK else None
        return q and time_cell(*q) + (f"<small>{seconds(p[0])} s, {p[3]}</small>" if p else "")

    # ---- rows and tables

    def columns(self, scenes):
        return self.engines + ([CPU] if any(self.cpu(k) for k in scenes) else [])

    def heading(self, e):
        return f"{NAMES[BLOOD]} on the CPU<small>{html.escape(self.processor)}</small>" if e == CPU else NAMES[e]

    def row(self, label, scene, cell, cols, what, denoised=False, wait=None):
        wait = self.waiting(scene) if wait is None else wait
        out = []
        for e in cols:
            on_cpu, who = self.cpu(scene), BLOOD if e == CPU else e
            o = self.scenes[scene].engine(who)
            if e == CPU and not on_cpu:
                x = '<span class="none">runs on the GPU</span>'
            elif e == BLOOD and scene in self.two:
                x = self.two[scene]
            elif e == BLOOD and on_cpu:
                x = '<span class="none">traced on the CPU, see the last column</span>'
            elif o and denoised and self.own_filter(e):
                x = ALONE
            elif o and who == BLOOD and wait:
                x = WAIT
            else:
                x = cell(self.scenes[scene], who, o) if o else None
            out.append(x)
        if not any(x and "<b>" in x for x in out):          # a row that nobody has yet stays off the page
            miss(f"{self.machine}: {scene}, {what} missing in every engine, row left out")
            return ""
        for e, x in zip(cols, out):
            if not x:
                miss(f"{self.machine}: {scene}, {e}, {what} missing")
        return f'<tr><th scope="row">{label}</th>' + "".join(f"<td>{x or NOT}</td>" for x in out) + "</tr>"

    def group(self, name, note, rows, cols):
        rows = [x for x in rows if x]
        return (f'<tbody><tr><th scope="rowgroup" colspan="{len(cols) + 1}">{name}' + (f"<small>{note}</small>" if note else "") + "</th></tr>"
                + "\n".join(rows) + "</tbody>") if rows else ""

    def head(self, first, caption, columns, of=""):
        return (f'<div class="wide" role="region" aria-label="{of}{first}, {self.machine}" tabindex="0"><table><caption>{caption}</caption><thead><tr><th scope="col">{first}</th>'
                + "".join(f'<th scope="col">{c}</th>' for c in columns) + "</tr></thead>")

    def metrics(self, targets, series=(), full=True, edits=False):
        """(name, note, cell, denoised, needs the full mode) of every row."""
        same = "16 samples, 3 denoiser passes. "
        seed = ". Only the random seed changes" + ("; the rows for small edits show what a change costs" if edits else "")
        out = [(f"Without denoiser, time to {100 * t:g}% error", "Equal quality", self.to(t, RAW, series), False, False) for t in targets]
        out.append(("Denoised, time to 1% error", "Equal quality", self.to(.01, CLEAN, series), True, False))
        if full:
            out.append(("Fastest clean picture", "The quickest denoised setting with less than 3% error. Not equal quality", self.fastest, True, False))
        out += [("Next picture, 1 denoiser pass", "Kept session, 16 samples. Not equal quality" + seed, self.following(True), True, False),
                ("Next picture, 3 denoiser passes", "Kept session, 16 samples. Not equal quality" + seed, self.following(False), True, False),
                ("Fixed cost of a picture and cost per sample", "Kept session, without denoiser. Approximate", self.fixed, False, False),
                ("Program start to first picture", same + "Shaders already cached", self.first, True, False),
                ("Loading and first-time work", "First picture minus next picture" + ("" if self.oidn else ". Bloodshot with its own filter, which is in both and cancels out"), self.loading, False, False)]
        if full:
            out += [(f"Small edit: {name}", "16 samples in every engine, so not equal quality. 3 denoiser passes. The change plus the new picture", self.edit(kind), False, False) for kind, name in KINDS.items()]
            out.append(("Defaults", "What you get if you change nothing but the choice of the GPU. Quality differs a lot", self.defaults, False, True))
        return out

    def rounds_text(self, scenes):
        n = sorted({len({r["round"] for r in self.scenes[k].pick(step="time", engine=e)}) for k in scenes for e in self.engines if self.scenes[k].engine(e)})
        if len(n) > 1:
            miss(f"{self.machine}: {', '.join(scenes)}: engines have different numbers of rounds: {n}")
        return f"Median and range of {n[0]} rounds" if len(n) == 1 and n[0] else "Median and range"

    def small(self, targets):
        """One table for all small scenes, a group of rows per number."""
        ks, blocks = self.has("small"), []
        cols = self.columns(ks)
        for t in sorted({t for k in ks for t in targets(k)}, reverse=True):
            on = [k for k in ks if t in targets(k)]
            off = [title(k) for k in ks if k not in on and t < min(targets(k))]
            blocks.append(self.group(f"Without denoiser, time to {100 * t:g}% error", "Equal quality" + (f". {join(off)}: reached by no engine" if off else ""),
                                     [self.row(title(k) + self.scenes[k].disagree(t), k, self.to(t, RAW), cols, f"time to {100 * t:g}%") for k in on], cols))
        changed = [k for k in ks if self.edits(k)]
        for name, note, cell, denoised, full in self.metrics((), edits=changed):
            limit = .01 if "1%" in name else .03 if cell == self.fastest else None
            blocks.append(self.group(name, note, [self.row(title(k) + (self.scenes[k].disagree(limit) if limit else ""), k, cell, cols, name, denoised)
                                                  for k in (changed if "edit:" in name else ks) if not (full and self.scenes[k].quick)], cols))
        return self.head("Scene", f"{self.machine}. {self.rounds_text(ks)}.", [self.heading(e) for e in cols]) + "\n".join(blocks) + "</table></div>\n" + "\n".join(self.everything(k) for k in ks)

    def large(self, k, targets):
        """One table for one scene, a row per number."""
        cols, s, rows, changed = self.columns([k]), self.scenes[k], [], self.edits(k)
        for name, note, cell, denoised, full in self.metrics(targets(k), edits=changed):
            if k in self.two:
                note = note.split(". Bloodshot")[0]
            if not (full and s.quick or "edit:" in name and not changed):
                limit = next((t for t in (.1, .05, .03, .01) if f" {100 * t:g}% error" in name), None)
                rows.append(self.row(f"{name}<small>{note}</small>" + (s.disagree(limit) if limit else ""), k, cell, cols, name, denoised))
        return (self.head("What", f"{title(k)}, {self.machine}. {self.rounds_text([k])}" + ("; 256 samples were timed once." if s.quick else "."), [self.heading(e) for e in cols], f"{title(k)}: ")
                + "<tbody>" + "\n".join(x for x in rows if x) + "</tbody></table></div>\n" + self.everything(k))

    def sizes(self, ks, targets):
        """The same scene at two sizes, with settings that both were measured with."""
        cols, both = self.columns(ks), [t for t in targets(ks[-1]) if all(t in targets(k) for k in ks)]
        blocks = [self.group(name, note, [self.row(title(k), k, cell, cols, name, denoised, any(map(self.waiting, ks))) for k in ks], cols) for name, note, cell, denoised, _ in self.metrics(both[-1:], ks, full=False) if "error" in name or "per sample" in name]
        return self.head("Size", f"{self.machine}. Median and range. Only settings that were measured at every size, so a time can differ from the table above.",
                         [self.heading(e) for e in cols], join([title(k) for k in ks]) + ": ") + "\n".join(blocks) + "</table></div>\n" + "\n".join(self.everything(k) for k in ks if SCENES[k]["group"] == "size")

    def everything(self, k):
        s, rows = self.scenes[k], []
        for e in self.engines:
            o = s.engine(e)
            if e == BLOOD and k in self.two:
                rows.append(f'<tr><td>{NAMES[e]}</td><td colspan="3">{self.two[k]}</td></tr>')
            if not o:
                continue
            who = f"{NAMES[BLOOD]} on the CPU" if e == BLOOD and self.cpu(k) else NAMES[e]
            if e == BLOOD and self.waiting(k):
                rows.append(f'<tr><td>{who}</td><td colspan="3">{WAIT}</td></tr>')
                continue
            for m, q in o["error"].items():
                for n in sorted(q, key=float):
                    t = o["seconds"].get(m, {}).get(n)
                    rows.append(f"<tr><td>{who}</td><td>{self.name(e, m, (n,))}</td><td>{seconds(t) + ' s' if t else 'not given: ' + self.unsure[k][e]['text'] if n == self.unsure.get(k, {}).get(e, {}).get('samples') else 'not timed'}</td><td>{error(q[n])}</td></tr>")
            if self.own_filter(e) and "16" in o["error"].get("filter", {}):
                x = error(o["error"]["filter"]["16"])
                more = [("first picture", s.pick(step="first", engine=e))] + [(f"{name} edit", s.pick(step="edit", engine=e, label="filter", kind=kind)) for kind, name in KINDS.items()]
                rows += [f"<tr><td>{who}</td><td>{what}: {self.name(e, 'filter', (16,))}</td><td>{seconds(median(r['seconds'] for r in q))} s</td><td>{x}</td></tr>" for what, q in more if q]
        out = self.head("Engine", "Median time in a kept session and median error, for every setting tried.", ["Setting", "Time", "Error"]) + "<tbody>" + "\n".join(rows) + "</tbody></table></div>"
        rows = []
        for e in self.engines:
            if e == BLOOD and self.waiting(k):
                continue
            for label in dict.fromkeys(r["label"] for r in s.pick(step="edit", engine=e)):
                if self.own_filter(e) and label != "raw":          # its own filter stands in the list above
                    continue
                for kind, name in KINDS.items():
                    q = s.pick(step="edit", engine=e, label=label, kind=kind)
                    if q:
                        m, n = q[-1]["mode"], q[-1]["n"]
                        rows.append(f"<tr><td>{NAMES[e]}</td><td>{name}</td><td>{of(q)}</td><td>{self.name(e, m, (n,))}, {error(s.engine(e)['error'][m][str(n)])} error</td></tr>")
        if rows:
            out += self.head("Engine", "Small edits, the change plus the new picture.", ["Edit", "Time", "Setting"]) + "<tbody>" + "\n".join(rows) + "</tbody></table></div>"
        return f"<details><summary>{title(k)}, {self.machine}: all settings</summary>{out}</details>"

    # ---- the short table

    def short(self, cols, targets, wins):
        out = []
        for k, s in self.scenes.items():
            if SCENES[k]["group"] == "size":
                continue
            row, tight = [], min(targets(k))
            for modes, target in ((RAW, tight), (CLEAN, .01)):
                got = {}
                # without Bloodshot's best setting nobody is the fastest, unless it is not compared here anyway
                wait = self.waiting(k) and not (modes is CLEAN and self.own_filter(BLOOD) and not self.cpu(k))
                for e in cols:
                    if e == CPU and not self.cpu(k) or e == BLOOD and self.cpu(k) or e != CPU and modes is CLEAN and self.own_filter(e):
                        continue
                    if wait and e in (BLOOD, CPU):
                        continue
                    got[e] = self.reach(k, BLOOD if e == CPU else e, modes, target)
                fair = [c for e, c in got.items() if c and e != CPU and c["bound"] != ">"]
                top = min(fair, key=lambda c: c["seconds"]) if fair and not wait else None
                for e in got if top and k not in self.two else ():
                    wins["of", e] = wins.get(("of", e), 0) + bool(got[e])
                for e in cols:
                    c = got.get(e)
                    if e == CPU and not self.cpu(k) or e == BLOOD and self.cpu(k):
                        row.append(f'<span class="sr">runs on the {"CPU" if self.cpu(k) else "GPU"}</span>')
                    elif e == BLOOD and k in self.two:
                        row.append('<span class="none">CPU<span class="sr">: rendered on the CPU, not timed</span></span>')
                    elif not c and wait and e in (BLOOD, CPU):
                        row.append('<span class="none">again<span class="sr">: being measured again with its setting for many lamps</span></span>')
                    elif not c:
                        row.append('<span aria-hidden="true">–</span><span class="sr">not compared</span>')
                    else:
                        t = "≤ " * (c["bound"] == "<=") + seconds(c["seconds"]) if c["bound"] != ">" else f'<span class="none">{left(c["error"], target)}<small>after {seconds(c["seconds"])}&nbsp;s</small></span>'
                        won = top and e != CPU and c["bound"] != ">" and c["lo"] <= top["hi"]
                        row.append(f'<b>{t}</b><span class="sr"> fastest</span>' if won else t)
                        wins[e] = wins.get(e, 0) + bool(won and k not in self.two)
            note = f"<small>without denoiser: {100 * tight:g}% error</small>" if tight != .03 else ""
            out.append(f'<tr><th scope="row">{brief(k)}{" *" if s.off(.01)[1] else ""}{note}</th>' + "".join(f"<td>{x}</td>" for x in row) + "</tr>")
        return f'<tbody><tr><th scope="rowgroup" colspan="{2 * len(cols) + 1}">{self.machine}</th></tr>' + "\n".join(out) + "</tbody>" if out else ""

    def match(self):
        pairs = ((BLOOD, VORK), (BLOOD, CYCLES), (VORK, CYCLES))
        rows = []
        for k, s in self.scenes.items():
            cells = []
            for a, b in pairs:
                g = s.gap(a, b) if s.ok else None
                if BLOOD in (a, b) and k in self.two:
                    cells.append('<span class="none">vork and Cycles only</span>')
                    continue
                if not g:
                    cells.append(NOT)
                    miss(f"{self.machine}: {k}, {a} and {b} not compared")
                    continue
                r = g["mean_ratio"]
                r = r if f"{a} / {b}" in s.score["references"] else [1 / x for x in r]
                cells.append(f"<b>{percent(g['difference'])}</b><small>average light {light(sum(r) / 3)}</small>")
            own = [s.score["references"][e]["own_error"] for e in (VORK, BLOOD, CYCLES) if e in s.score["references"]] if s.ok else []
            if own and max(own) > .02:
                miss(f"{self.machine}: {k}, a converged picture still has {100 * max(own):.2f}% noise, more than the method text allows for")
            cells.append(f"{100 * max(own):.2f}%" if own else NOT)
            rows.append(f'<tr><th scope="row">{title(k)}</th>' + "".join(f"<td>{c}</td>" for c in cells) + "</tr>")
        return self.head("Scene", f"Difference between the converged pictures, {self.machine}. The error measure is described below. Average light is the first engine compared with the second.",
                         [f"{NAMES[a]} and {NAMES[b]}" for a, b in pairs] + ["Noise left, largest of the engines"]) + "<tbody>" + "\n".join(rows) + "</tbody></table></div>"


# ---- pictures

def size(file):
    """Width and height of a JPEG file."""
    b, i = file.read_bytes(), 2
    while b[i + 1] not in (0xC0, 0xC1, 0xC2):
        i += 2 + int.from_bytes(b[i + 2:i + 4], "big")
    return int.from_bytes(b[i + 7:i + 9], "big"), int.from_bytes(b[i + 5:i + 7], "big")


def tools():
    try:
        import numpy
        import OpenEXR
        from PIL import Image
        return numpy, OpenEXR, Image
    except ImportError as e:
        return e.name


def pictures(tables, out):
    """Pictures of every scene: from the Mac, or from the other machine where the Mac has none."""
    lib, folder, done = tools(), out / "pictures", {}
    folder.mkdir(parents=True, exist_ok=True)
    before = {x.name for x in folder.glob("*.jpg")}
    for k in SCENES:
        shots, why = {}, "no results"
        for t in tables:
            if k in t.scenes and not shots:
                try:
                    shots, used = draw(t.scenes[k], k, t, folder, lib), t
                except (OSError, RuntimeError) as e:
                    why = str(e).split("\n")[0]
        if not shots:
            if any(k in t.scenes for t in tables):
                miss(f"pictures: {k}: none ({why})")
            continue
        done[k] = {}
        for kind in ("dn", "ref") if SCENES[k]["group"] != "size" else ("ref",):
            row = [shots[e, kind] for e in used.engines if (e, kind) in shots]
            if len(row) < len(used.engines):
                miss(f"pictures: {k}: {len(used.engines) - len(row)} of the {'converged' if kind == 'ref' else '16-sample'} pictures missing")
            if row:
                done[k][kind] = '<div class="shots">' + "\n".join(row) + "</div>"
    page = "".join(x for q in done.values() for x in q.values())
    for name in before:                   # only pictures of these results may stay on the page
        if name not in page:
            (folder / name).unlink()
    return done


def draw(s, k, table, folder, lib):

    def read(name):
        if isinstance(lib, str):
            raise OSError(f"{lib} is not installed")
        np, exr, _ = lib
        with exr.File(str(s.folder / Path(name).name), separate_channels=True) as f:
            c = f.channels()
            return np.stack([np.asarray(c[x].pixels, np.float32) for x in "RGB"], -1)

    def mean(e):
        q = [r["file"] for r in s.pick(step="ref", engine=e) if (s.folder / Path(r["file"]).name).exists()]      # one part is enough for a picture
        total = 0
        for name in q:
            total = total + read(name).astype("f8")
        return total / len(q) if q else None
    on = [e for e in (VORK, BLOOD, CYCLES) if s.pick(step="ref", engine=e)]
    if not on:
        return {}
    refs = {e: mean(e) for e in on if e in table.engines or e == on[0]}
    kept = refs[on[0]] is None            # the large EXR files are not here: take the pictures an earlier run drew from them
    if kept:
        refs = {e: e for e in refs}
    else:
        np, _, image = lib
        lum = refs[on[0]].mean(-1)        # the same exposure and curve as score.py
        gain = .35 / float(np.median(lum[lum > 1e-5]))

    def save(x, name):
        if kept:
            return size(folder / name)
        x = np.maximum(x * gain, 0)
        x = x / (1 + x)
        x = np.where(x <= .0031308, 12.92 * x, 1.055 * np.power(np.maximum(x, 1e-9), 1 / 2.4) - .055)
        image.fromarray(np.uint8(np.clip(x, 0, 1) * 255 + .5)).save(folder / name, quality=90, subsampling=0, optimize=True)
        return x.shape[1], x.shape[0]
    shots = {}
    for e in table.engines:
        o = s.engine(e)
        shot = sorted(s.pick(step="error", engine=e, mode=THREE[e], n=16), key=lambda r: r["seed"])
        for kind, x, note in (("dn", (e if kept else read(shot[0]["file"])) if shot else None, "16 samples, 3 denoiser passes"), ("ref", refs.get(e), "converged")):
            if x is None or (kind == "dn" and SCENES[k]["group"] == "size"):       # the page shows no such picture
                continue
            name = f"{k}-{e.replace('.', '')}-{'16-samples' if kind == 'dn' else 'converged'}.jpg"
            w, h = save(x, name)
            if kind == "dn":
                t, err = o["seconds"].get(THREE[e], {}).get("16"), o["error"].get(THREE[e], {}).get("16")
                if e == BLOOD and table.waiting(k):
                    t = err = None
                note += f", {seconds(t)} s on the {table.machine.split()[-1]}" if t else ""
                note += f", {error(err)} error" if err is not None else ""
                if e == BLOOD and table.cpu(k):
                    note = "16 samples, own filter, traced on the CPU"
            alt = html.escape(f"{SCENES[k]['alt']}, rendered by {NAMES[e]}, {'16 samples with denoiser' if kind == 'dn' else 'converged'}")
            shots[e, kind] = (f'<figure><a href="pictures/{name}"><img src="pictures/{name}" width="{w}" height="{h}" loading="lazy" alt="{alt}"></a>'
                              f"<figcaption>{NAMES[e]}: {note}</figcaption></figure>")
    return shots


# ---- page

def prose(text, what):
    if not text.strip():
        miss(f"text: {what}")
        return ""
    return "\n".join(f"<p>{html.escape(p.strip(), quote=False)}</p>" for p in text.split("\n\n") if p.strip())


def amount(file):
    """The table of code sizes, and the numbers its text uses."""
    if not file.exists():
        miss(f"{file.name} of the hand-written versions is not there, the section about code is left out")
        return {}
    scenes = json.loads(file.read_text())["scenes"]
    who, what = {n.lower(): NAMES[e] for e, n in SHORT.items()}, ("lines", "tokens", "words")
    got = {k: {e: scenes[k][e]["total"] for e in who} for k in CODE}
    total = {e: {m: sum(got[k][e][m] for k in CODE) for m in what} for e in who}

    def row(label, q, mark=""):
        return f'<tr{mark}><th scope="row">{label}</th>' + "".join(f"<td>{q[e][m]:,}</td>" for e in who for m in what) + "</tr>"
    table = ('<div class="wide" role="region" aria-label="Size of the code" tabindex="0"><table class="short"><thead><tr><td></td>'
             + "".join(f'<th scope="colgroup" colspan="3">{n}</th>' for n in who.values()) + '</tr><tr><th scope="col">Scene</th>'
             + "".join(f'<th scope="col">{m.capitalize()}</th>' for _ in who for m in what) + "</tr></thead><tbody>"
             + "\n".join(row(label, got[k]) for k in CODE for label in [CODE_TITLE.get(k) or title(k)]) + "\n" + row("Total", total, ' class="total"') + "</tbody></table></div>")
    t, room, shared = {e: total[e]["tokens"] for e in who}, {e: got["room"][e]["tokens"] for e in who}, {e: scenes["lamps"][e]["shared_total"]["lines"] for e in who}
    if abs(t["vork"] / t["cycles"] - 1) > .03 or room["cycles"] > .85 * min(room["vork"], room["bloodshot"]) or shared["vork"] != shared["cycles"]:
        miss("the sentences under the table of code sizes no longer match counts.json")
    v = dict(table_code=table, **{f"tokens_{e}": f"{n:,}" for e, n in t.items()}, **{f"room_{e}": f"{n:,}" for e, n in room.items()},
             scatter_python=str(shared["vork"]), scatter_blood=str(shared["bloodshot"]))
    return v


def count(table, modes, targets):
    """Who reaches how many of the error targets first, among the engines that are compared."""
    first = {e: 0 for e in table.engines if not (modes is CLEAN and table.own_filter(e))}
    for k in table.scenes:
        if table.waiting(k):
            raise SystemExit(f"{table.machine}: {k} waits for a setting, the count would not be complete")
        for t in targets if k not in table.two else ():
            got = {e: c["seconds"] for e in first for c in [table.reach(k, e, modes, t)] if c and c["bound"] != ">"}
            if got:
                first[min(got, key=got.get)] += 1
    return first


def tally(tables):
    """The sentence under the title and the list below the first table. Where Bloodshot's denoised pictures are not compared,
    the targets with and without a denoiser are counted apart."""
    say = lambda x: join([f"{SHORT[e]} {n}" for e, n in sorted(x.items(), key=lambda y: -y[1])])
    lead, lines = [], []
    for t in tables:
        raw, clean = count(t, RAW, (.1, .05, .03)), count(t, CLEAN, (.03, .02, .01))
        if raw.keys() == clean.keys():
            both = {e: raw[e] + clean[e] for e in raw}
            top, *rest = sorted(both, key=lambda e: -both[e])
            lead.append(f"on the {t.machine}, {SHORT[top]} is first to {both[top]} of {sum(both.values())} error targets, {join([f'{SHORT[e]} to {both[e]}' for e in rest])}")
            lines.append(f"{t.machine}: {say(both)}, of {sum(both.values())}.")
        else:
            top, *rest = sorted(raw, key=lambda e: -raw[e])
            who = join([SHORT[e] for e in clean])
            lead.append(f"on the {t.machine}, {SHORT[top]} is first to {raw[top]} of {sum(raw.values())} targets without a denoiser, {join([f'{SHORT[e]} to {raw[e]}' for e in rest])}, "
                        f"while with a denoiser only {who} are compared, and {join([f'{SHORT[e]} is first to ' + (f'all {n}' if n == sum(clean.values()) else f'{n} of {sum(clean.values())}') for e, n in clean.items() if n])}")
            lines += [f"{t.machine}, without a denoiser: {say(raw)}, of {sum(raw.values())}.",
                      f"{t.machine}, with a denoiser: {say(clean)}, of {sum(clean.values())}. Only these two are compared, because Bloodshot’s denoiser runs on the CPU there."]
        out = [brief(k) for k, x in SCENES.items() if t.machine in x.get("two", {})]
        lines += [f"Not counted on the {t.machine.split()[-1]}: {join(out)[0].lower() + join(out)[1:]}, because Bloodshot renders that scene on the CPU there."] if out else []
    text = "; ".join(lead)
    return text[0].upper() + text[1:] + ".", (
        '<h3 id="count">How many error targets each engine reaches first</h3>\n<ul>\n' + "\n".join(f"<li>{x}</li>" for x in lines)
        + "\n</ul>\n<p>The targets are 10%, 5% and 3% error without a denoiser, and 3%, 2% and 1% with one, in every scene. A target that no engine reaches is left out. "
        "The shortest median counts, however small its lead. Easy targets with a denoiser can be met by the same picture with one sample, so that picture counts more than once.</p>")


def differ(tables):
    """The footnote of the first table: scenes whose converged pictures differ by more than its tightest target."""
    found = {}
    for t in tables:
        for k, s in t.scenes.items():
            e, span = s.off(.01) if SCENES[k]["group"] != "size" else (None, "")
            if span:
                found.setdefault(e, {}).setdefault(k, {}).setdefault(span, []).append(t.machine.split()[-1])
    if not found:
        return ""
    parts = []
    for e, q in found.items():
        each = join([f"{brief(k)[0].lower()}{brief(k)[1:]} " + join([x + (f" on the {join(on)}" if len(spans) > 1 else "") for x, on in spans.items()]) for k, spans in q.items()])
        parts.append((f"{SHORT[e]}’s converged picture differs from the other two by more than 1%: " if e else "The converged pictures differ by more than 1%: ") + each)
    return f'<p class="note">* {". ".join(parts)}. Small differences in time mean little there.</p>'


def chart(table, targets):
    """Bars for the time to the tightest target without a denoiser. Each scene has its own axis from zero."""
    left_, full, row, y, out, said = 116, 184, 15, 14, [], []
    for k, s in table.scenes.items():
        if SCENES[k]["group"] == "size":
            continue
        t = min(targets(k))
        got = {e: table.reach(k, e, RAW, t) for e in table.engines if not (e == BLOOD and k in table.two)}
        got = {e: c for e, c in got.items() if c}
        reached = [c["seconds"] for c in got.values() if c["bound"] != ">"]
        if not reached:
            continue
        name = brief(k) + (f", {100 * t:g}% error" if t != .03 else "")
        out.append(f'<text class="head" x="0" y="{y}">{name}</text>')
        y += 5
        for e, c in got.items():
            out.append(f'<text x="0" y="{y + 11}">{NAMES[e]}</text>')
            if c["bound"] == ">":
                note = f"not reached: {left(c['error'], t)} after {seconds(c['seconds'])} s"
                out.append(f'<text class="out" x="{left_ + 4}" y="{y + 11}">{note}</text>')
            else:
                note, w = f"{seconds(c['seconds'])} s", max(full * c["seconds"] / max(reached), .5)
                out.append(f'<rect x="{left_}" y="{y + 1.5}" width="{w:.1f}" height="{row - 3}"/><text x="{left_ + w + 4:.1f}" y="{y + 11}">{note}</text>')
            said.append(f"{name}, {NAMES[e]}: {note}")
            y += row
        out.append(f'<line x1="{left_}" x2="{left_}" y1="{y - row * len(got)}" y2="{y}"/>')
        y += 22
    return (f'<figure><figcaption>{table.machine}: seconds to 3% error, no denoiser</figcaption>\n<svg viewBox="0 0 345 {y - 18}" role="img" aria-label="{table.machine}. {html.escape("; ".join(said))}">\n'
            + "\n".join(out) + "\n</svg></figure>")


def edit_limits(tables):
    """Which denoisers have no timed edits, from the rows."""
    edits = [(t, k, r) for t in tables for k, s in t.scenes.items() for r in s.pick(step="edit")]
    optix = sorted({f"{title(k)} on the {t.machine.split()[-1]} with {r['n']} samples" for t, k, r in edits if r["mode"] == "odn"})
    out = "Cycles with the OptiX denoiser was " + (f"timed in edits only in {join(optix)}." if optix else "not timed in edits.")
    out += " Bloodshot with shared light candidates was not timed in edits." if not any(r["mode"].startswith("ris") for _, _, r in edits) else ""
    for t in tables:
        have = {k for u, k, r in edits if u is t and r["engine"] == BLOOD}
        none = [title(k) for k in t.scenes if k in have and not any(u is t and k == x and r["mode"] == "filter" for u, x, r in edits)]
        out += f" On the {t.machine.split()[-1]}, Bloodshot with its own filter was not timed in edits of {join(none)}." if none else ""
    return out


def day(t):
    q = time.localtime(t)
    return f"{q.tm_mday} {time.strftime('%B %Y', q)}"


def main():
    a = ARGS
    a.add_argument("--code", type=Path, default=HERE / "counts.json")
    a.add_argument("--out", type=Path, default=HERE.parent.parent / "docs")
    a.add_argument("--repository", default=REPOSITORY)
    a.add_argument("--strict", action="store_true")
    q = a.parse_args()
    texts = json.loads((HERE / "texts.json").read_text())
    engines = [VORK, BLOOD, CYCLES]
    m4 = Table("Apple M4", RUN / "m4", engines, True)
    l4 = Table("NVIDIA L4", RUN / "l4", engines, False) if (RUN / "l4").is_dir() else None
    tables = [t for t in (m4, l4) if t and t.scenes]
    if not tables:
        raise SystemExit("not written: there is no measured scene")
    on = [k for k in SCENES if any(k in t.scenes for t in tables)]
    large, small = [k for k in on if SCENES[k]["group"] == "large"], [k for k in on if SCENES[k]["group"] == "small"]
    quick = [k for k in on if any(k in t.scenes and t.scenes[k].quick for t in tables)]
    flags = {x for x, y in dict(m4=m4 in tables, l4=l4 in tables, large=large, small=small, quick=quick, many=[k for k in on if SCENES[k].get("many_lamps")],
                                large_edits=any(t.scenes[k].quick and t.edits(k) for t in tables for k in t.scenes), published=q.repository).items() if y} | set(on)
    v = {}

    def targets(k, known={}):
        """5% and 3% without denoiser; 10% and 5% where no engine on any machine reaches 3%."""
        if k not in known:
            got = [t.reach(k, e, RAW, .03) for t in tables if k in t.scenes for e in engines]
            known[k] = (.05, .03) if any(c and c["bound"] != ">" for c in got) else (.1, .05)
        return known[k]

    # in short
    cols, wins = engines + ([CPU] if any(t.cpu(k) for t in tables for k in t.scenes) else []), {t: {} for t in tables}
    pair = "".join(f'<th scope="col">{NAMES.get(e, NAMES[BLOOD] + " on the CPU")}</th>' for e in cols)
    body = "\n".join(t.short(cols, targets, wins[t]) for t in tables)
    v["short"] = prose(texts.get("short", ""), "in short")
    v["table_short"] = ('<p class="note" id="short-note">Seconds to equal quality. The shortest time is bold, or several where their ranges overlap.'
                        + (" –: not compared, because Bloodshot’s denoiser runs on the CPU there." if "–" in body else "")
                        + (" Grey: the target was not reached; this is the error after the longest time we tried." if ">after " in body else "")
                        + (" Again: being measured again with its setting for many lamps; until then no time in that row is bold or counted." if ">again<" in body else "")
                        + (" CPU: Bloodshot renders this scene on the CPU on Linux, so we compare only vork and Cycles there. That row is not counted below." if any(t.two for t in tables) else "") + (" ≤: reached with the smallest setting." if "≤ " in body else "") + '</p>'
                        '<div class="wide" role="region" aria-label="In short" tabindex="0"><table class="short" aria-describedby="short-note">'
                        f'<thead><tr><td></td><th scope="colgroup" colspan="{len(cols)}">3% error, no denoiser</th><th scope="colgroup" colspan="{len(cols)}">1% error, denoised</th></tr>'
                        f'<tr><th scope="col">Scene</th>{pair}{pair}</tr></thead>' + body + "</table></div>" + differ(tables))
    v["charts"] = '<div class="charts">\n' + "\n".join(chart(t, targets) for t in tables) + '\n</div>\n<p class="note">Seconds to 3% error without a denoiser, in Room to 5%. Shorter is better. Every scene has its own axis, which starts at zero and ends at the slowest engine that reached the target. So compare bars within a scene, and the numbers between scenes.</p>'
    v["lead"], v["tally"] = tally(tables)

    # the scenes
    shots = pictures(tables, q.out)
    def text(k):
        x = texts["wins"].get(k, "")
        if SCENES[k].get("many_lamps") and x.strip():
            if any(k in t.scenes and t.waiting(k) for t in tables):
                miss(f"text: wins, {title(k)} is left off until Bloodshot's setting for many lamps is measured; it was written without it")
                return ""
            if not re.search("candidates|many lamps", x):
                miss(f"text: wins, {title(k)} is left off: it does not mention Bloodshot's setting for many lamps, so it seems older than those results")
                return ""
        # a sentence that points to the rows for edits waits for them
        if not any(k in t.scenes and t.edits(k) for t in tables) and (y := re.sub(r"(?<=\.)\s+[^.]*\brows for edits\b[^.]*\.", "", x)) != x:
            miss(f"text: wins, {title(k)}: the sentence about the rows for edits is left off until there are such rows")
            x = y
        return prose(x, f"wins, {title(k)}")
    parts = []
    for k in large:
        beside = [x for x in on if SCENES[x].get("beside") == k]
        parts.append(f'<h3 id="{k}">{title(k)}</h3>\n<p>{SCENES[k]["about"]}</p>\n{shots.get(k, {}).get("dn", "")}\n{text(k)}\n' + "\n".join(t.large(k, targets) for t in tables if k in t.scenes))
        for t in tables:
            ks = [x for x in beside if x in t.scenes] + [k]
            if len(ks) > 1 and k in t.scenes:
                parts.append(f"<h4>{join([title(x) for x in ks])}, {t.machine}</h4>\n<p>" + " ".join(SCENES[x]["about"] for x in ks[:-1])
                             + (" With 16 lamps, multiple importance sampling on the lamps stays on in Cycles." if "lamps16" in ks else "") + "</p>\n" + t.sizes(ks, targets))
    v["large_scenes"] = "\n".join(parts)
    v["about_small"] = "<ul>\n" + "\n".join(f"<li><strong>{title(k)}.</strong> {SCENES[k]['about']}</li>" for k in small) + "\n</ul>"
    v["small_tables"] = "\n".join(f"<h3>{t.machine}</h3>\n{t.small(targets)}" for t in tables if t.has("small"))
    v["small_wins"] = "\n".join(f"<h3>{title(k)}: where each engine wins</h3>\n{x}" for k in small for x in [text(k)] if x)
    v["small_pictures"] = "\n".join(f"<h3>{title(k)}</h3>\n{shots[k]['dn']}" for k in small if "dn" in shots.get(k, {}))
    v["converged_pictures"] = "\n".join(f"<details><summary>{title(k)}</summary>{shots[k]['ref']}</details>" for k in on if "ref" in shots.get(k, {}))
    flags |= {"small_pictures"} if v["small_pictures"] else set()
    v["liked"] = prose(texts["liked"], "what we liked about Bloodshot")
    flags |= {"liked"} if v["liked"] else set()

    # method
    v["match"] = "".join(t.match() for t in tables)
    when = sorted(r["when"] for s in m4.scenes.values() for r in s.rows if r["step"] in ("time", "first", "edit"))
    v["measured"] = " ".join(x for x in (
        "The Mac was timed on " + day(when[0]) + (f" to {day(when[-1])}" if day(when[0]) != day(when[-1]) else "") + "." if when else "",
        "The L4 results are from the same scripts." if l4 in tables else "The L4 has not been measured yet.") if x)
    lines = []
    for t in tables:
        parts = {}
        for k, s in t.scenes.items():
            parts.setdefault(max(sum(r["spp"] for r in s.pick(step="ref", engine=e, seed=x)) for e in s.score["engines"] for x in {r["seed"] for r in s.pick(step="ref", engine=e)}), []).append(title(k))
        lines.append(f"on the {t.machine.split()[-1]} " + join([f"{n:,}" + (f" ({', '.join(ks)})" if len(parts) > 1 else "") for n, ks in sorted(parts.items())]))
    v["ref_samples"] = "; ".join(lines)
    noise = [x["own_error"] for t in tables for s in t.scenes.values() for x in s.score["references"].values() if "own_error" in x]
    v["ref_noise"] = f"at most {percent(max(noise))}" if noise else "about 0.6%"
    gaps = [abs(x - y) for k in m4.scenes if l4 and k in l4.scenes for e in engines if m4.scenes[k].engine(e) and l4.scenes[k].engine(e)
            for m in ("dn", "dn1", "filter") for n, x in m4.scenes[k].engine(e)["error"].get(m, {}).items() for y in [l4.scenes[k].engine(e)["error"].get(m, {}).get(n)] if y and min(x, y) >= .006]
    if gaps and max(gaps) > .002:
        miss(f"the errors of the denoised pictures differ by up to {100 * max(gaps):.2f} points between the machines; read the method text about errors again")
    v["ref_check"] = (f" As a check: the same denoised settings, measured on both machines against separate converged pictures, differ by at most {math.ceil(1000 * max(gaps) - 1e-6) / 10:g} percentage points where the error is 0.6% or more." if gaps else "")
    v["bounces"] = "; ".join(f"{n} in {join([title(k) for k in on if SCENES[k]['bounces'] == n])}" for n in sorted({SCENES[k]["bounces"] for k in on}))
    follow = [f"the small edits of {title(k)} on the {t.machine}" for t in tables for k in t.scenes if SCENES[k]["group"] == "large" and not t.edits(k)]
    follow += [f"{title(k)} on the {t.machine}, for vork and Cycles only" for t in tables for k, x in SCENES.items() if t.machine in x.get("two", {}) and k not in t.scenes]
    v["follow"] = join(follow) if follow else ""
    flags |= {"follow"} if follow else set()
    v["quick_scenes"] = join([title(k) for k in quick]) if quick else ""

    # code
    code = amount(q.code)
    v.update(code)
    flags |= {"code"} if code else set()

    # what is not here
    gone = []
    for k in SCENES:
        there = [t for t in tables if k in t.scenes]
        for t in tables if SCENES[k]["group"] != "size" else ():
            if t not in there:
                why = SCENES[k].get("missing", "")
                why = why.get(t.machine, "") if isinstance(why, dict) else why
                if not why:
                    miss(f"scenes.json: {k} has no results for the {t.machine} and no reason (missing)")
                gone.append((title(k), t.machine if there else "", html.escape(why or "not measured yet").rstrip(".")))
    v["later"] = "<ul>\n" + "\n".join(f"<li>{x}{' on the ' + m if m else ''}: {why}.</li>" for x, m, why in dict.fromkeys(gone)) + "\n</ul>\n" if gone else ""
    listed = [k for k in on if SCENES[k].get("listed")]
    flags |= {"listed"} if listed else set()
    v["listed_scenes"], v["listed_date"] = join([title(k) for k in listed]) if listed else "", join(list(dict.fromkeys(SCENES[k]["listed"] for k in listed))) if listed else ""
    lines = []
    for k, m in VERSIONS["machines"].items():
        if k not in flags:
            continue
        if not m["details"].strip():
            miss(f"versions.json: details of the machine {m['name']} (chip, memory, system version)")
        lines.append(f"<tr><td>{html.escape(m['name'])}</td><td>{html.escape(m['details']) or 'Details to be added.'}</td></tr>")
    v["machines"] = "\n".join([f"<tr><td>{n}</td><td>{VERSIONS[n.lower()]['details']}</td></tr>" for n in SHORT.values()] + lines)
    date = time.strptime(VERSIONS["date"], "%Y-%m-%d")
    v["versions"] = f"Results of {date.tm_mday} {time.strftime('%B %Y', date)}: {NAMES[VORK]}, {NAMES[BLOOD]}, {NAMES[CYCLES]} (Blender {VERSIONS['cycles']['version']})"
    v["run"] = RUN.name
    if RUN == RUNS[-1] and v["versions"] not in (HERE.parent.parent / "README.md").read_text():
        miss(f"README.md does not begin with: {v['versions']}")
    v["repository"] = html.escape(q.repository.rstrip("/"))
    v["edit_limits"] = edit_limits(tables)
    for k in {k for k, x in texts["wins"].items() if x.strip()} - set(SCENES):
        miss(f"text: wins has a text for {k}, which is no scene in scenes.json")

    page = (HERE / "template.html").read_text()
    for _ in range(3):          # {{#name}}...{{/name}} stays when name is a flag, {{^name}}...{{/name}} when it is not
        page = re.sub(r"\{\{([#^])(\w+)\}\}((?:(?!\{\{[#^]\2\}\}).)*?)\{\{/\2\}\}\n?", lambda k: k[3].removeprefix("\n") if (k[2] in flags) == (k[1] == "#") else "", page, flags=re.S)
    page = re.sub(r"\{\{(\w+)\}\}", lambda k: v[k[1]], page)
    if "{{" in page:
        raise SystemExit("not written: a mark in template.html was not filled")
    (q.out / "index.html").write_text(page)
    print(q.out / "index.html")
    for m in dict.fromkeys(m for m, _ in planned):
        print(f"Not measured on {m}, not on its part of the page: {', '.join(k for x, k in planned if x == m)}")
    print("\n".join(["Still missing:"] + [f"  {x}" for x in missing]) if missing else "Complete.")
    raise SystemExit(1 if q.strict and missing else 0)


if __name__ == "__main__":
    main()
