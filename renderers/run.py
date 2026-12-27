"""Everything with one command: run.py CONFIG.json [--scenes a,b] [--rounds 3] [--steps check,ref,error,time,score,edit]

Writes the scene files, builds the Bloodshot films that changed, checks on Linux what each engine runs on, and measures
one scene after the other. Steps that have their rows are skipped, so the command can be stopped and started again.
The step `start` times program start to first picture alone. README.md explains the configuration.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import settings

HERE = Path(__file__).resolve().parent


def installed(c):
    """Stop when the installed programs are not the versions named in versions.json of the run."""
    env = dict(HOME=c["home"], PATH="/usr/bin:/bin:/usr/sbin:/sbin")
    say = lambda *argv: subprocess.run([*argv], env=env, capture_output=True, text=True).stdout.strip()
    v = c["versions"]
    for name, want, got in (("vork", v["vork"]["version"], say(*c["vork"].values(), "--version")),
                            ("Bloodshot", v["bloodshot"]["commit"], say("git", "-C", c["bloodshot"], "rev-parse", "HEAD")),
                            ("Blender", v["cycles"]["version"], say(c["blender"], "--version"))):
        if want not in got.split("\n")[0].split():
            raise SystemExit(f"{name}: {c['run']}/versions.json says {want}, but installed is: {got[:200] or 'nothing that answers'}")


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("config")
    a.add_argument("--scenes", help="default: scenes in the configuration")
    a.add_argument("--rounds", type=int, default=3)
    a.add_argument("--steps", default="check,ref,error,time,score,edit")
    q = a.parse_args()
    c = settings.load(q.config)
    for p in (c["bloodshot"], c["blender"], *c["vork"].values(), *([c["box"]] if c["box"] else [])):
        if not Path(p).exists():
            raise SystemExit(f"{p} does not exist; check {q.config}")
    installed(c)
    names = q.scenes.split(",") if q.scenes else c["scenes"]
    env = dict(HOME=c["home"], PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="C.UTF-8" if sys.platform == "linux" else "en_US.UTF-8")
    Path(c["home"]).mkdir(parents=True, exist_ok=True)

    def run(script, *argv):
        subprocess.run([sys.executable, "-u", HERE / script, *map(str, argv)], env=env, check=True)
    run("prepare.py", c["work"], c["bloodshot"], *names)
    age = lambda p: p.stat().st_mtime if p.exists() else 0
    repo = Path(c["bloodshot"])
    old = [n for n in names if age(repo / f"target/bb_{n}") < age(repo / f"src/examples/studies/bb_{n}.blood")]
    if old:
        subprocess.run([*([c["box"]] if c["box"] else []), "/bin/bash", HERE / "build_films.sh", repo, *old], env=env, check=True)
    steps = q.steps.split(",")
    if "check" in steps and sys.platform == "linux":
        run("check_linux.py", q.config, *names)
    for n in names:
        for step in steps:
            if step == "score":
                run("score.py", q.config, n)
            elif step != "check":
                for r in range(q.rounds if step in ("time", "start", "edit") else 1):
                    run("measure.py", q.config, n, step, r)


if __name__ == "__main__":
    main()
