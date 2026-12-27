"""Shared layout: a repeatable jittered grid."""
import numpy as np


def roll(i, k):
    """Integer hash of item i and channel k to [0, 1)."""
    x = (np.asarray(i, np.uint64) * 747796405 + k * 2891336453 + 1) % 2**32
    y = (((x >> ((x >> 28) + 4)) ^ x) * 277803737) % 2**32
    return (((y >> 22) ^ y) >> 8) / 2**24


def scatter(count, columns, spacing, jitter, height, size, seed):
    """Positions (x, y up, z), turns about the vertical and scales."""
    i = np.arange(count)
    r = [roll(i, seed * 8 + k) for k in range(5)]
    rows = -(-count // columns)
    x = (i % columns - (columns - 1) / 2 + jitter * (r[0] - 0.5)) * spacing
    z = (i // columns - (rows - 1) / 2 + jitter * (r[1] - 0.5)) * spacing
    y = height[0] + (height[1] - height[0]) * r[2]
    return np.stack([x, y, z], 1), 2 * np.pi * r[3], size[0] + (size[1] - size[0]) * r[4]
