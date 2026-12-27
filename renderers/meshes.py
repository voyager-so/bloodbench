"""Shared triangle meshes. Every engine reads the same positions, normals, UVs and indices.

File layout (little endian): u32 magic 'BBM1', u32 vertices, u32 indices, u32 zero, then
positions f32x3, normals f32x3, uvs f32x2 (V=0 is the top row, as in glTF), indices u32.
"""
import functools
import inspect

import numpy as np

MAGIC = 0x314D4242
HEADER = 16


def recipe(fn):
    """Remember how a mesh was made, so that a film can build the same one in code."""
    @functools.wraps(fn)
    def made(*args, **kw):
        m = fn(*args, **kw)
        bound = inspect.signature(fn).bind(*args, **kw)
        bound.apply_defaults()
        m.recipe = (fn.__name__, dict(bound.arguments))
        return m
    return made


class Mesh:
    recipe = None

    def __init__(self, p, n, uv, idx):
        self.p = np.asarray(p, np.float32).reshape(-1, 3)
        self.n = np.asarray(n, np.float32).reshape(-1, 3)
        self.uv = np.asarray(uv, np.float32).reshape(-1, 2)
        self.idx = np.asarray(idx, np.uint32).reshape(-1)
        assert len(self.p) == len(self.n) == len(self.uv) and len(self.idx) % 3 == 0
        assert self.idx.max() < len(self.p)

    @property
    def triangles(self):
        return len(self.idx) // 3

    def write(self, path):
        with open(path, "wb") as f:
            np.array([MAGIC, len(self.p), len(self.idx), 0], np.uint32).tofile(f)
            for a in (self.p, self.n, self.uv, self.idx):
                a.tofile(f)


def _circle(n):
    """cos and sin around a full turn whose last point is exactly the first, so surfaces close."""
    a = 2 * np.pi * (np.arange(n + 1) % n) / n
    return np.cos(a), np.sin(a)


def _grid(nu, nv, flip=False):
    i, j = np.meshgrid(np.arange(nu), np.arange(nv), indexing="ij")
    a = (i * (nv + 1) + j).ravel()
    b, c, d = a + 1, a + nv + 1, a + nv + 2
    t = np.stack([a, b, c, b, d, c], 1) if not flip else np.stack([a, c, b, b, c, d], 1)
    return t.ravel()


def _oriented(p, n, uv, idx):
    """Wind triangles to agree with the normals and drop degenerate ones."""
    t = np.asarray(idx).reshape(-1, 3)
    p, n = np.asarray(p, np.float64), np.asarray(n, np.float64)
    face = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    keep = (face ** 2).sum(1) > 1e-24
    t, face = t[keep], face[keep]
    bad = (face * n[t].sum(1)).sum(1) < 0
    t[bad] = t[bad][:, [0, 2, 1]]
    return Mesh(p, n, uv, t)


@recipe
def plane(sx, sz):
    x, z = sx / 2, sz / 2
    return Mesh([[-x, 0, -z], [x, 0, -z], [x, 0, z], [-x, 0, z]], [[0, 1, 0]] * 4,
                [[0, 0], [1, 0], [1, 1], [0, 1]], [0, 2, 1, 0, 3, 2])


@recipe
def box(sx, sy, sz):
    p, n, uv, idx = [], [], [], []
    h = np.array([sx, sy, sz]) / 2
    for axis in range(3):
        for s in (-1, 1):
            u, v = (axis + 1) % 3, (axis + 2) % 3
            b = len(p)
            for a, c in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                q = np.zeros(3)
                q[axis], q[u], q[v] = s, a, c
                p.append(q * h)
                m = np.zeros(3)
                m[axis] = s
                n.append(m)
                uv.append([(a + 1) / 2, (c + 1) / 2])
            idx += [b, b + 1, b + 2, b, b + 2, b + 3]
    return _oriented(p, n, uv, idx)


@recipe
def sphere(r=1.0, nu=96, nv=48):
    u, v = np.meshgrid(np.linspace(0, 1, nu + 1), np.linspace(0, 1, nv + 1), indexing="ij")
    c, s = _circle(nu)
    ring = np.sin(np.pi * v)
    ring[:, [0, -1]] = 0
    n = np.stack([ring * c[:, None], np.cos(np.pi * v), ring * s[:, None]], -1).reshape(-1, 3)
    return _oriented(n * r, n, np.stack([u, v], -1).reshape(-1, 2), _grid(nu, nv))


def roll(i, k):
    """Integer hash to [0, 1), exact in float32; the films use the same few lines."""
    i = np.asarray(i, np.uint64)
    m = np.uint64(0xFFFFFFFF)
    u = lambda n: np.uint64(n)
    x = (i * u(747796405) + u(k) * u(2891336453) + u(1)) & m
    y = (((x >> ((x >> u(28)) + u(4))) ^ x) * u(277803737)) & m
    return (((y >> u(22)) ^ y) >> u(8)).astype(np.float64) / 16777216.0


HILLS = ((.42, .31, .23, .4), (.23, .73, .57, 1.7), (.11, 1.7, 1.31, 3.1), (.05, 4.1, 3.7, .9), (.018, 11.3, 9.7, 2.2))


@recipe
def terrain(size, n):
    """n x n quads of rolling ground with fine detail."""
    a = (np.arange(n + 1) / n - .5) * size
    x, z = np.meshgrid(a, a, indexing="ij")
    y, dx, dz = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
    for h, fx, fz, p in HILLS:
        y += h * np.sin(fx * x + p) * np.sin(fz * z + 2 * p)
        dx += h * fx * np.cos(fx * x + p) * np.sin(fz * z + 2 * p)
        dz += h * fz * np.sin(fx * x + p) * np.cos(fz * z + 2 * p)
    nrm = np.stack([-dx, np.ones_like(x), -dz], -1).reshape(-1, 3)
    nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
    uv = np.stack([x / size + .5, z / size + .5], -1).reshape(-1, 2)
    return _oriented(np.stack([x, y, z], -1).reshape(-1, 3), nrm, uv, _grid(n, n))


@recipe
def rock(r, nu, nv, seed):
    """Lumpy ball."""
    q = [float(roll(seed, k)) * 6.2831853 for k in range(6)]

    def at(a, b):
        d = np.stack([np.sin(b) * np.cos(a), np.cos(b), np.sin(b) * np.sin(a)], -1)
        f = (1 + .16 * np.sin(3 * d[..., 0] + q[0]) * np.sin(4 * d[..., 1] + q[1]) + .10 * np.sin(7 * d[..., 2] + q[2]) * np.sin(6 * d[..., 0] + q[3])
             + .03 * np.sin(23 * d[..., 1] + q[4]) * np.sin(19 * d[..., 2] + q[5]))
        return d * (r * f)[..., None]
    i, j = np.meshgrid(np.arange(nu + 1), np.arange(nv + 1), indexing="ij")
    a, b = 2 * np.pi * (i % nu) / nu, np.pi * j / nv
    e = .01
    p = at(a, b)
    n = np.cross(at(a, b + e) - at(a, b - e), at(a + e, b) - at(a - e, b))
    pole = (j == 0) | (j == nv)
    n[pole] = 0
    n[..., 1][j == 0] = 1
    n[..., 1][j == nv] = -1
    for k, s in ((0, 1.), (nv, -1.)):
        p[:, k] = (0, float(at(np.float64(0), np.float64(k * np.pi / nv))[1]), 0)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    flip = (n * p).sum(-1) < 0
    n[flip] *= -1
    uv = np.stack([i / nu, 1 - j / nv], -1).reshape(-1, 2)
    return _oriented(p.reshape(-1, 3), n.reshape(-1, 3), uv, _grid(nu, nv))


def scatter(count, nx, spacing, jitter, y0, y1, s0, s1, seed):
    """Positions, yaw and scale on a jittered grid around the origin."""
    i = np.arange(count, dtype=np.uint64)
    r = [roll(i, seed * 8 + k) for k in range(5)]
    nz = (count + nx - 1) // nx
    x = ((i % np.uint64(nx)).astype(float) - (nx - 1) / 2 + jitter * (r[0] - .5)) * spacing
    z = ((i // np.uint64(nx)).astype(float) - (nz - 1) / 2 + jitter * (r[1] - .5)) * spacing
    return np.stack([x, y0 + (y1 - y0) * r[2], z], -1), 6.2831853 * r[3], s0 + (s1 - s0) * r[4]
