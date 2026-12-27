# vork, Bloodshot and Cycles on the same scenes: the scripts

These scripts render the same scenes in three path tracers and measure how long each takes to reach the same error. We
make vork, one of the three. [docs/protocol.md](../docs/protocol.md) has the rules, the settings and everything we changed on the way.

We tried the Linux steps once on a freshly rented machine with an NVIDIA L4 (a container with Ubuntu 26.04, driver 595.112.13),
for the scene `spheres` only, and corrected them afterwards. Installing and running took about 13 minutes. The errors were the same as
ours, and the times without a denoiser within 9%.

We tried the Mac steps once in an empty folder on a Mac mini with an M4 that we had used before, also for `spheres` only.
Installing and running took about 17 minutes. Xcode was already installed. The errors were the same as ours, and most times within 3%.

The scripts in this folder are a cleaned copy of the ones we used:
unused scenes and options are removed, and the parts that belonged to our own machines are replaced by general ones.

## Versions

| | Version | Source |
| --- | --- | --- |
| vork | 0.9.6 | installer at https://vork.world/install |
| Bloodshot | commit `6b5a676769831cd8b230d7186de4006cc06c3e53`, built with Blood 0.0.23 | https://github.com/anomalyco/bloodshot |
| Cycles | Blender 5.3.0, official build | https://download.blender.org/release/Blender5.3/ |

We used a Mac mini with an Apple M4 (10 CPU cores, 10 GPU cores, 16 GB, macOS 26.7.3) and a Linux machine with an NVIDIA
L4 (driver 620.70.06, 8 threads of an AMD EPYC 7R13, 30 GB, Ubuntu 26.04.1).

## Install

Put everything into this folder. Every engine gets its own home folder, `home`, so install into that. You need Python 3.9 or later. On a Mac,
the one that comes with Apple's Command Line Tools is enough. Do the steps for [your Mac](#first-on-a-mac) or [Linux](#first-on-linux) first.

```sh
mkdir -p home

# vork
curl -fsSL https://vork.world/install -o install-vork.sh
HOME="$PWD/home" VERSION=0.9.6 PREFIX="$PWD/vork-0.9.6" sh install-vork.sh

# Bloodshot, from source
git clone https://github.com/anomalyco/bloodshot
git -C bloodshot checkout 6b5a676769831cd8b230d7186de4006cc06c3e53
(export HOME="$PWD/home"; cd bloodshot && ./scripts/bloodshot setup)

# Python packages for the scripts
python3 -m venv venv
venv/bin/pip install numpy OpenEXR
```

### First, on a Mac

You need Apple Silicon, macOS 15 or later, and the Xcode Command Line Tools (`xcode-select --install`), which bring git, a
compiler and Python. Homebrew is not needed.

Install Blender 5.3.0 into Applications. Or keep it in this folder:

```sh
curl -fsSLO https://download.blender.org/release/Blender5.3/blender-5.3.0-macos-arm64.dmg
hdiutil attach -nobrowse -readonly -mountpoint "$PWD/blender-dmg" blender-5.3.0-macos-arm64.dmg
cp -R blender-dmg/Blender.app .
hdiutil detach blender-dmg
```

and write `"blender": "Blender.app/Contents/MacOS/Blender"` into `config-mac.json`.

### First, on Linux

You need x64, a recent NVIDIA driver, and Ubuntu 26.04 or another distribution with FFmpeg 8 and Clang 19 or later. Ubuntu 24.04 is
too old to build this version of Bloodshot. vork alone needs only glibc 2.35.

```sh
sudo apt-get update
sudo apt-get install --no-install-recommends git curl unzip xz-utils python3-venv clang glslc pkg-config \
  libavcodec-dev libavformat-dev libswscale-dev libcairo2-dev libexif-dev libfontconfig-dev libfreetype-dev \
  libfribidi-dev libharfbuzz-dev libicu-dev libpng-dev libglu1-mesa-dev zlib1g-dev \
  libwayland-dev libxcb1-dev libxkbcommon-dev libvulkan1 libegl1 \
  libgl1 libsm6 libxext6 libxfixes3 libxi6 libxrender1 libxkbcommon0

# wgpu-native, for Bloodshot
curl -fsSLO https://github.com/gfx-rs/wgpu-native/releases/download/v29.0.1.1/wgpu-linux-x86_64-release.zip
mkdir -p home/.local/opt/wgpu-29
unzip -q wgpu-linux-x86_64-release.zip -d home/.local/opt/wgpu-29

# Blender
curl -fsSL https://download.blender.org/release/Blender5.3/blender-5.3.0-linux-x64.tar.xz | tar xJ
```

- Our rented machine already had some of these packages, so a bare system may need one or two more.
  [Bloodshot's Linux guide](https://github.com/anomalyco/bloodshot/blob/6b5a676769831cd8b230d7186de4006cc06c3e53/docs/setup.md#linux-headless) lists what it needs.
  If Blender does not start, `ldd blender-5.3.0-linux-x64/blender` names the libraries that are missing.
- If Bloodshot says `failed to open headless GPU shell`, a package was missing when its film was built, or `libegl1` is missing now.
  After adding a package, delete the old build before you try again: `rm -rf bloodshot/target/bb_* home/blood-cache`.
- Bloodshot can fall back to the processor. The first step of the command below reports whether it did.

## Run

Close other programs. Then, on a Mac:

```sh
venv/bin/python run.py config-mac.json
```

On Linux with an NVIDIA card:

```sh
venv/bin/python run.py config-linux.json
```

The command can be stopped and started again: what is already measured is skipped. `--scenes spheres,room` runs only some
scenes. `--steps start` repeats program start to first picture alone, in rounds that have no such row yet.
On a new installation Bloodshot's program start can take about 2 seconds in the normal run. Repeated with `--steps start --rounds 6`
it took 0.54 seconds, close to ours; we don't know why.

Results are in `out/SCENE/score.json` (errors, times, and time to equal error) and `out/SCENE/rows.jsonl` (every single
picture). On Linux, `out/check/check.json` says what each engine really ran on.

## Our results

Every run has its own folder in `results/`. `results/2026-12-27_vork-0.9.6_bloodshot-6b5a676_cycles-5.3.0/` has
`versions.json`, the one place where the versions stand, and the folders `m4/` and `l4/` with what we measured, one folder per scene:

- `rows.jsonl`: every single measurement. `step` says what it is: `ref` a part of a converged picture, `error` a picture for
  the error, `time` a timed picture in a kept session, `first` a program start, `edit` a small change, `exr` saving a picture.
  `anchor` is a repeated check picture and not a result. `time-done` and `many-done` only mark a finished round. `when` is Unix time. [The protocol](../docs/protocol.md) explains the settings.
- `score.json`: errors, median times with their range, and the time to equal error, calculated by `score.py`.
- `l4/check.json`: what each engine really ran on. We removed the names of our folders and two scenes we dropped later. Its pictures are not
  the ones we compare: the engines had their usual clamps on bright samples, and vork its usual bounce limits. That is why the mean
  colours in it differ between the engines, above all in `room`. In `modes`, `filter: GPU` says only where the picture was traced; the filter itself runs on the
  processor.
- `m4/spheres/rows-replaced.jsonl`: six timings of Bloodshot (one denoiser pass, 4 samples) that were replaced, because the first picture of each round was slow. `rows-again.jsonl`: the
  repeat of the whole scene with all three programs. Only those six rows were taken from it.
- `rows-old-film.jsonl` in the ball scenes: Bloodshot's timings with our first film, which calculated the places of the balls again for every picture. They are replaced.
- `m4/grid1m/rows-ways.jsonl` and `m4/grid100k/rows-ways.jsonl`: other ways to run Bloodshot in the ball scenes. `bloodshot-each` is the first film, `bloodshot-once` the present one, and
  `bloodshot-pack` keeps the finished rows of all balls and hands them over through a field its documentation doesn't mention. `step` `batch` is its mode for single pictures from one start (`--stills`).
- `m4/memory.json`, `l4/memory.json`: peak memory per engine, scene and mode in MiB. The README explains how it was counted. On the L4 `gpu` and `main` are in its tables; `card` is the whole card and includes
  420 MiB that the driver keeps for itself.

**The pictures named in the rows (`file`) are not included.** They are EXR files of up to 11 MB each,
too large for a repository. The errors in `score.json` can therefore not be calculated again from this repository alone. Running the
scripts makes the pictures again.

## Build the page from them

```sh
python3 page/fill.py
```

This writes `../docs/index.html` from the newest run in `results/` and the files in `page/`, and leaves the pictures as they are. It needs only
Python. `page/texts.json` and `page/template.html` are written by hand, also the numbers in their sentences.
`page/counts.json` has the counts of the code in `examples/`.

## Add a run

1. Make a folder in `results/`, named like the others by date and versions. Copy `versions.json` into it and change it: date, versions, Bloodshot's full commit, and the machines.
2. Install the new versions, and write the folder (`run`) and the new paths into the configuration. Choose an empty folder for `out`.
3. Run the command. It stops if an installed program isn't the version in `versions.json`.
4. Copy `rows.jsonl` and `score.json` of every scene from `out/` into `m4/` or `l4/` of the new folder, on Linux also `out/check/check.json`. Never change the folder of an older run, except to correct an error, and say so in the README.
5. Read the sentences in `page/texts.json`, `page/scenes.json`, `page/template.html` and the README again: the numbers in them are written by hand. Then build the page.

If only one program is new, the other two can be reused only when the machine, its driver and system, and the scenes are unchanged. Otherwise all three are measured again.

## Configuration

Paths are relative to the configuration file.

| Key | Meaning |
| --- | --- |
| `run` | the folder of the run in `results/`; its `versions.json` says which versions have to be installed |
| `work`, `out`, `home` | scene files, results, and the home folder of the engines |
| `bloodshot`, `blender`, `vork` | the checkout and the two programs |
| `device` | `METAL` or `OPTIX`, for Cycles |
| `scenes`, `short` | what to run, and which of them in the short mode |
| `skip` | engines left out of a scene, for example `{"grid1m": ["bloodshot"]}` |
| `ref_spp` | samples in each of the four parts of a converged picture, in steps of 1,024 |
| `bloodshot_oidn` | `false` outside macOS, where Bloodshot has no Open Image Denoise |
| `box` | optional: a script that Bloodshot is started through, for example `blood-box` |

`blood-box` uses bubblewrap to run Bloodshot without a network and without access to the rest of your home folder.
We ran it in a box like this on Linux. Ours also added the packages that
Bloodshot needs, because that machine did not have them installed.

## Files

- `scenes.py`, `meshes.py`: the scenes, described once for all engines. The random numbers use the constants of PCG by Melissa O'Neill
  ([pcg-random.org](https://www.pcg-random.org/))
- `prepare.py`, `files.py`, `emit_vork.py`, `emit_blood.py`, `emit_neutral.py`, `build_films.sh`: write each engine's input
- `engines.py`, `cycles_worker.py`: keep the three engines open and send them requests
- `run.py`, `settings.py`, `measure.py`, `score.py`, `exr.py`, `check_linux.py`: measure and score
- `page/`: builds the results page; `results/`: our measurements
- `examples/`: five of the scenes written by hand for each engine
