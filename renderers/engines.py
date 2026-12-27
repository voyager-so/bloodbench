"""A kept session of each engine, with nothing from the login environment."""
import json
import os
import subprocess
import time
from pathlib import Path


def environment(home, **extra):
    home = Path(home).resolve()
    (home / "tmp").mkdir(parents=True, exist_ok=True)
    env = dict(HOME=str(home), TMPDIR=str(home / "tmp"), PATH="/usr/bin:/bin:/usr/sbin:/sbin", LANG="en_US.UTF-8")
    if "XDG_RUNTIME_DIR" in os.environ:
        env["XDG_RUNTIME_DIR"] = os.environ["XDG_RUNTIME_DIR"]
    env.update({k: str(x) for k, x in extra.items()})
    return env


class Session:
    def __init__(self, argv, env, cwd, log):
        self.log = open(log, "a")
        self.start = time.monotonic()
        self.proc = subprocess.Popen([str(a) for a in argv], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     stderr=self.log, text=True, env=env, cwd=cwd)

    def call(self, **request):
        t = time.monotonic()
        self.proc.stdin.write(json.dumps(request) + "\n")
        self.proc.stdin.flush()
        for line in self.proc.stdout:
            if not line.startswith("{"):
                self.log.write(line)
                continue
            reply = json.loads(line)
            if "ok" not in reply:
                continue
            reply["seconds"] = time.monotonic() - t
            reply["since_start"] = time.monotonic() - self.start
            if not reply["ok"]:
                raise RuntimeError(f"{request}: {reply.get('error')}")
            return reply
        raise RuntimeError(f"session ended with {self.proc.wait()} at {request}")

    def end(self, **request):
        self.call(**request)
        self.proc.stdin.close()
        self.proc.wait(timeout=60)
        self.log.close()

    def __enter__(self):
        return self

    def __exit__(self, kind, *_):
        if self.proc.poll() is None:
            if kind is None:
                self.close()
            else:
                self.proc.kill()
                self.proc.wait()


class Vork(Session):
    def __init__(self, binary, home, log, **env):
        super().__init__([Path(binary).resolve(), "session"], environment(home, **env), Path(home).resolve(), log)
        self.hello = self.call(op="hello")

    def open(self, scene):
        return self.call(op="open", scene=str(Path(scene).resolve()))

    def render(self, out, profile="std/path", channels=None, at=0, **settings):
        """EXR paths carry %06d; a still at 0 writes frame 000000."""
        q = dict(op="render", out=str(Path(out).resolve()), profile=str(profile), at=at)
        if settings:
            q["set"] = settings
        if channels:
            q["channels"] = channels
        return self.call(**q)

    def close(self):
        self.end(op="close")


class Bloodshot(Session):
    def __init__(self, repo, film, home, log, box="", **env):
        # box: a script that runs the command it is given, such as blood-box; empty runs the film directly
        super().__init__([*([box] if box else []), Path(repo).resolve() / "target" / film, "--session"], environment(home, **env),
                         Path(repo).resolve(), log)

    def set(self, **values):
        return self.call(cmd="set", values=values)

    def render(self, out, at="f0", **options):
        return self.call(cmd="render", at=at, out=str(Path(out).resolve()), **options)

    def close(self):
        self.end(cmd="quit")


class Cycles(Session):
    """The worker prints replies among Blender's own output; Session keeps that output in the log."""
    def __init__(self, blender, device, home, log, args=()):
        worker = Path(__file__).resolve().parent / "cycles_worker.py"
        cache = Path(home).resolve() / "optix-cache"        # else OptiX shares /var/tmp with every other program
        cache.mkdir(parents=True, exist_ok=True)
        super().__init__([Path(blender).resolve(), *args, "-b", "--factory-startup", "--python", worker, "--", device],
                         environment(home, OPTIX_CACHE_PATH=cache), Path(home).resolve(), log)
        self.hello = self.reply()

    def reply(self):
        for line in self.proc.stdout:
            if line.startswith('{"ok"'):
                return dict(json.loads(line), since_start=time.monotonic() - self.start)
            self.log.write(line)
        raise RuntimeError(f"Blender ended with {self.proc.wait()}")

    def load(self, scene):
        return self.call(op="load", scene=str(Path(scene).resolve()))

    def set(self, render=None, extra=None, **cycles):
        """extra: light_mis (bool), multiple importance sampling on the lamps."""
        return self.call(op="set", cycles=cycles, render=render or {}, **(extra or {}))

    def edit(self, kind):
        return self.call(op="edit", kind=kind)

    def render(self, out, **kw):
        return self.call(op="render", out=str(Path(out).resolve()), **kw)

    def close(self):
        self.end(op="quit")
