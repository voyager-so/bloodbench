"""Linear pictures as float32 height x width x 3."""
import numpy as np
import OpenEXR


def read(path, layer=""):
    with OpenEXR.File(str(path), separate_channels=True) as f:
        c = f.channels()
        pre = layer + "." if layer else ""
        return np.stack([np.asarray(c[pre + k].pixels, np.float32) for k in "RGB"], -1)


def channels(path):
    with OpenEXR.File(str(path), separate_channels=True) as f:
        return sorted(f.channels())
