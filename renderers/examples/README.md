# The same scenes, written by hand

Five of the scenes, written directly for each engine with its normal settings, as someone would who wants the picture and
not a benchmark. They are not the code that was timed: that is generated from `scenes.py`. One AI agent wrote all of them
after reading the documentation of the three engines.

`scatter.py` places the blocks and lamps of the lamps scene for vork and Cycles. The Bloodshot version has its own copy of that function.

| Scene | vork, in `vork/` | Cycles, in `cycles/` |
| --- | --- | --- |
| spheres | `vork render spheres.json --out spheres.png --profile std/path` | `blender -b -P spheres.py -- --cycles-device METAL` |
| room | `vork render room.json --out room.png --profile bounces.json` | `blender -b -P room.py -- --cycles-device METAL` |
| lamps | `PYTHONPATH=.. python3 lamps.py` | `PYTHONPATH=.. blender -b --python-use-system-env -P lamps.py -- --cycles-device METAL` |
| grid100k | `python3 grid100k.py` | `blender -b -P grid100k.py -- --cycles-device METAL` |
| walk, a camera move | `vork render walk.json --out walk.mp4 --profile std/path` | `blender -b -P walk.py -- --cycles-device METAL` |

On an NVIDIA card use `--cycles-device OPTIX`. The Python versions for vork need its Python package.

For Bloodshot, copy the files of `bloodshot/` into `src/examples/studies/` of a Bloodshot checkout and run there:

```sh
./scripts/bloodshot build src/examples/studies/code_spheres.blood
BLOODSHOT_DENOISE=oidn ./target/code_spheres --still spheres.png --at f0
```

The other stills work the same way. The camera move ends with `--render walk.mp4` instead of `--still` and `--at`.
