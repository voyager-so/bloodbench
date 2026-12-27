"""Engine-neutral scenes. Y up, metres, linear Rec.709, light energy in watts.

A scene is a dict: size, env, camera, bounces, meshes, materials, objects, lights and optional batches and lamps.
`edit` names one small edit ('material', 'camera', 'geometry') applied to it. Only plain shapes, matte surfaces, plain
metal and small lamps are used, so that nothing but the light transport can differ. The lamps are small because in
Bloodshot a lamp is a panel that also blocks and absorbs light; in vork and Cycles light passes through it.
"""
import functools

import numpy as np

import meshes as M

def mat(base, rough=.5, metal=0., **kw):
    return dict(base=tuple(base), rough=rough, metal=metal, **kw)


def rect(eye, aim, w, h, energy, color=(1, 1, 1), **kw):
    """One-sided Lambertian rectangle, hidden from the camera only."""
    return dict(kind="rect", eye=eye, aim=aim, w=w, h=h, energy=energy, color=color, **kw)


def obj(mesh, material, at=(0, 0, 0), scale=1., quat=(0, 0, 0, 1), **kw):
    return dict(mesh=mesh, mat=material, at=at, scale=scale, quat=quat, **kw)


def turn(axis, degrees):
    a = np.asarray(axis, float)
    a /= np.linalg.norm(a)
    h = np.radians(degrees) / 2
    return tuple(float(x) for x in (*(a * np.sin(h)), np.cos(h)))


def camera(eye, aim, lens, fstop=0., focus=None):
    return dict(eye=eye, aim=aim, lens=lens, fstop=fstop,
                focus=focus if focus else float(np.linalg.norm(np.subtract(eye, aim))))


LAMP_COLORS = ((1, .72, .42), (1, .86, .66), (.62, .8, 1), (1, .5, .3))


def spheres():
    """A lamp over a plane with matte and metal spheres."""
    def matte(*c):
        return mat(c, 1., matte=True)
    return dict(
        size=(1280, 720), env=(0., 0., 0.), camera=camera((0, 2.6, 5.4), (0, .35, 0), 40),
        meshes=dict(floor=M.plane(30, 30), ball=M.sphere(1, 128, 64)),
        materials=dict(floor=matte(.5, .5, .5), red=matte(.6, .12, .08), white=matte(.75, .75, .75), blue=matte(.1, .2, .5),
                       metal=mat((.85, .85, .85), .3, 1.)),
        objects=[obj("floor", "floor"), obj("ball", "red", (-1.6, .5, 0), .5), obj("ball", "white", (-.5, .5, .5), .5),
                 obj("ball", "metal", (.6, .5, -.2), .5), obj("ball", "blue", (1.6, .5, .4), .5)],
        lights=[rect((-1.5, 4, 1.5), (0, 0, 0), .5, .5, 300)],
        edits=dict(material=("metal", .2), camera=(.25, 0, 0), geometry=(2, (0, .12, 0))))


def room():
    """A closed matte room whose small lamp shines at the ceiling: everything else is lit by bounced light.
    The black plate behind the lamp absorbs what comes back to it, as Bloodshot's lamp does by itself."""
    def matte(*c):
        return mat(c, 1., matte=True)
    w, h, d, t = 5., 3., 6., .1
    return dict(
        size=(1280, 720), env=(0., 0., 0.), bounces=12, camera=camera((0, 1.5, 2.8), (0, 1.2, -1), 24),
        meshes=dict(slab=M.box(1, 1, 1), ball=M.sphere(1, 128, 64)),
        materials=dict(white=matte(.75, .75, .75), red=matte(.6, .1, .07), green=matte(.12, .4, .15), blue=matte(.1, .2, .5),
                       metal=mat((.85, .85, .85), .3, 1.), black=matte(0., 0., 0.)),
        objects=[obj("slab", m, a, s) for m, a, s in (
            ("white", (0, -t / 2, 0), (w, t, d)), ("white", (0, h + t / 2, 0), (w, t, d)), ("red", (-w / 2 - t / 2, h / 2, 0), (t, h, d)),
            ("green", (w / 2 + t / 2, h / 2, 0), (t, h, d)), ("white", (0, h / 2, -d / 2 - t / 2), (w, h, t)), ("white", (0, h / 2, d / 2 + t / 2), (w, h, t)),
            ("blue", (1.1, .5, -1.2), (.9, 1., .9)),
            ("black", (0, 2.29, -.5), (.2, .01, .2)))] + [obj("ball", "white", (-1., .6, -1.), .6), obj("ball", "metal", (.2, .3, .2), .3)],
        lights=[rect((0, 2.3, -.5), (0, 3, -.5), .2, .2, 200)],
        edits=dict(material=("metal", .2), camera=(.25, 0, 0), geometry=(8, (0, .12, 0))))


def lamps(count=1024, nx=24):
    """Small lamps over matte blocks. Their number changes, the area they cover, their size and their total power do not."""
    def matte(*c):
        return mat(c, 1., matte=True)
    return dict(
        size=(1280, 720), env=(0., 0., 0.), camera=camera((0, 1.7, 19), (0, 1.3, 0), 28),
        meshes=dict(ground=M.plane(60, 80), block=M.box(.8, 1.4, .8), ball=M.sphere(1)),
        materials=dict(ground=matte(.22, .21, .20), block=matte(.45, .42, .40), post=mat((.85, .85, .85), .3, 1.)),
        objects=[obj("ground", "ground"), obj("ball", "post", (-1.6, .7, 13.), .7)],
        batches=[dict(mesh="block", mat="block", count=240, nx=12, spacing=2.1, jitter=.7, y0=.2, y1=.7, s0=.7, s1=1.3, seed=3)],
        lamps=dict(count=count, nx=nx, spacing=24. / nx, jitter=.8, y0=2.6, y1=4.6, s0=.15, s1=1., seed=5, w=.04,
                   energy=9. * 1024 / count, colors=LAMP_COLORS),
        lights=[], edits=dict(material=("post", .2), camera=(.25, 0, 0), geometry=(1, (0, .12, 0))))


def triangles():
    """6.5 million unique triangles, matte and metal."""
    n = 40
    m = {f"rock{k}": M.rock(1, 256, 128, 20 + k) for k in range(n)}
    p, yaw, sc = M.scatter(n, 8, 1.9, .8, .1, .35, .35, .8, 9)
    return dict(
        size=(1280, 720), env=(.45, .55, .75), bounces=6, camera=camera((0, 2.6, 9.5), (0, .4, 0), 35),
        meshes=dict(ground=M.terrain(24, 1400), **m),
        materials=dict(ground=mat((.33, .27, .20), 1., matte=True), rock=mat((.42, .40, .38), 1., matte=True), bronze=mat((.72, .43, .2), .3, 1.)),
        objects=[obj("ground", "ground")] + [
            obj(f"rock{k}", "bronze" if k % 7 == 3 else "rock", tuple(p[k].tolist()), float(sc[k]), turn((0, 1, 0), float(np.degrees(yaw[k])))) for k in range(n)],
        lights=[rect((-7, 9, 5), (0, 0, 0), .5, .5, 6500, (1, .9, .76))],
        edits=dict(material=("bronze", .2), camera=(.25, 0, 0), geometry=(21, (0, .12, 0))))


def grid(count):
    """The same matte sphere in a regular grid."""
    nx = int(round(count ** .5))
    a = 40. / nx
    return dict(
        size=(1280, 720), env=(.55, .65, .85), bounces=6, camera=camera((0, 5.5, 24), (0, 0, 2), 35),
        meshes=dict(ground=M.plane(120, 120), ball=M.sphere(1, 32, 16), big=M.sphere(1, 128, 64)),
        materials=dict(ground=mat((.30, .25, .19), 1., matte=True), ball=mat((.46, .43, .39), 1., matte=True), big=mat((.85, .85, .85), .3, 1.)),
        objects=[obj("ground", "ground"), obj("big", "big", (0, 1.6, 8), 1.2)],
        batches=[dict(mesh="ball", mat="ball", count=nx * nx, nx=nx, spacing=a, jitter=0., y0=.35 * a, y1=.35 * a, s0=.35 * a, s1=.35 * a, seed=7)],
        lights=[rect((-14, 18, 10), (0, 0, 0), 1, 1, 24000, (1, .9, .75))],
        edits=dict(material=("big", .2), camera=(.25, 0, 0), geometry=(1, (0, .12, 0))))


SCENES = dict(spheres=spheres, room=room, lamps16=functools.partial(lamps, 16, 3), lamps=lamps, grid100k=functools.partial(grid, 99856),
              grid1m=functools.partial(grid, 1000000), triangles=triangles)


def load(name, edit=None):
    s = SCENES[name]()
    s["name"] = name
    s.setdefault("batches", [])
    s.setdefault("bounces", 8)
    if s.get("lamps"):
        q = s["lamps"]
        p, _, power = M.scatter(*(q[k] for k in ("count", "nx", "spacing", "jitter", "y0", "y1", "s0", "s1", "seed")))
        for i in range(q["count"]):
            e = tuple(p[i].tolist())
            s["lights"].append(rect(e, (e[0], 0, e[2]), q["w"], q["w"], q["energy"] * float(power[i]), q["colors"][i % len(q["colors"])]))
    if edit:
        apply(s, edit)
    return s


def apply(s, edit):
    e = s["edits"][edit]
    if edit == "material":
        s["materials"][e[0]]["rough"] = e[1]
    elif edit == "camera":
        c = s["camera"]
        c["eye"] = tuple(np.add(c["eye"], e).tolist())
    else:
        o = s["objects"][e[0]]
        o["at"] = tuple(np.add(o["at"], e[1]).tolist())
