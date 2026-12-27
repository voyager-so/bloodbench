# Method and protocol

The scripts are in [renderers/](../renderers/), the results in [the README](../README.md) and in
[renderers/results/](../renderers/results/), one folder per run, named by date and versions.

## Scenes

| Name | What it is | Bounces | Mode |
| --- | --- | --- | --- |
| `spheres` | three matte balls and a metal one on a floor under a lamp of 50 × 50 cm | 8 | full |
| `room` | a closed room with a small lamp that shines at the ceiling | 12 | full |
| `lamps` | 1,024 lamps of 4 × 4 cm over 240 matte blocks and a metal ball | 8 | short |
| `lamps16` | the same with 16 lamps, only on the M4 | 8 | short |
| `grid100k` | one matte ball placed 99,856 times, and a large metal ball | 6 | short |
| `grid1m` | the same with a million balls on the same area | 6 | short |
| `triangles` | 6.5 million triangles, none repeated: rough ground and 40 rocks, matte and metal | 6 | short |

All are 1280 × 720. We made all of them, and we make vork.

## Matching

- One description ([`scenes.py`](../renderers/scenes.py)) generates the vork scene, the Bloodshot film and the Cycles scene. Camera, resolution,
  linear colours, roughness and lamp power in watts are equal. vork and Cycles read the same mesh files; the film
  calculates the same meshes with the same formulas.
- Bloodshot's bounce limit N shades N surfaces, vork's and Cycles' N + 1. Bloodshot gets one bounce more.
- In Bloodshot a lamp is a panel that absorbs light coming back to it. In vork and Cycles that light passes through. The
  panels cast no shadow and the lamps are small. In `room` a black plate behind the lamp makes it absorb the same in all three.
- Not matched: the pixel filter. Bloodshot averages over one pixel, vork and Cycles use Blackman-Harris over 1.5 pixels.

## Settings

- 1, 4, 16, 64 and 256 samples per pixel. No clamp on bright samples in any engine, no adaptive sampling.
- **vork:** `std/path` with the scene's bounce limit, without its clamp and its adaptive sampling, everything else as shipped. Its denoiser always makes three passes
  of Open Image Denoise: two for the helper images (surface colour and direction), one for the picture.
- **Bloodshot:** its path tracer. On macOS with Open Image Denoise in one pass (its default) and in three. With three we
  also turn on its full precision option. Its own filter with three steps in the full mode, and on Linux in every mode:
  outside macOS it has no Open Image Denoise, and its filter runs on the processor.
- **Bloodshot with many lamps:** in scenes with 16 lamps or more it is measured without and with its setting for many
  lamps, `candidates: 8`: 8 light candidates per pixel, shared between neighbouring pixels. We show both times to an error
  target, and the faster one counts as Bloodshot's result, or the one that ended closer if neither gets
  there. With this setting neighbouring pixels are not independent samples; the error against the converged picture counts
  all the same. The converged picture is made without it.
  In the results these settings are `ris` without a denoiser, `risdn` and `risdn3` with one and three passes of Open Image
  Denoise, and `risfilter` with its own filter.
- **Cycles:** on the GPU, with the light tree, without its glossy filter, with persistent data. Open Image Denoise on the
  GPU in three passes (its default) and in one; on NVIDIA also the OptiX denoiser. With more than 32 lamps, multiple
  importance sampling on the lamps is off. Blender's default is on, and the converged pictures use it.
- **Three passes are the matched row.** One pass is shown where an engine offers it.
- **Defaults**, in the full mode: what someone gets who chooses nothing but the GPU. vork uses `std/final`, which is not a
  path tracer, and `std/path` as shipped is shown beside it. Bloodshot: 32 samples, 8 bounces, no denoiser. Cycles:
  Blender's factory settings.

## Converged pictures and error

- Each engine is measured against its own converged picture, so none is the judge of another. The converged pictures are
  compared with each other in pairs, and a difference above the error target is reported.
- A converged picture is the average of four independent parts, without denoiser, clamp or other shortcuts. Each part has
  1,024 samples on the M4 and 4,096 on the L4, for `triangles` 1,024 on both.
- Error: all pictures of a scene get one brightness factor, the curve x / (1 + x) and the sRGB curve. The error is the
  root mean square difference from the converged picture, divided by the root mean square value of the converged picture.
  It is the median of three seeds.
- The noise left in the converged picture is estimated from its two halves and subtracted, as squares. It was up to 0.6%
  in `spheres`, 1.3% in `room` and 1.1% in `lamps16` on the M4, and 0.3% in `spheres`, 0.6% in `room` and 0.7% in `lamps` on the L4. Results below about 0.6% are not reliable.
- Targets: 10%, 5% and 3% without a denoiser, 3%, 2% and 1% with one. The time to a target is interpolated on logarithmic
  axes between the two nearest settings.

## Timing

- Every engine stays open between pictures. Time runs from the request to the answer and includes saving an 8-bit PNG
  with the engine's own writer.
- Three rounds; the order of the engines rotates. Each setting is rendered once before it is timed. In a round 1, 4 and
  16 samples are timed twice, 64 and 256 once.
- Blender's factory settings are timed in the first round only and without a warm-up, because they take minutes.
- **First picture:** from starting the program to the saved PNG, 16 samples, three denoiser passes where an engine has
  them. Shaders are already cached. Compiling the Bloodshot film is not included.
- **Next picture:** between the pictures of a kept session only the random seed changes. The edits show what a change costs.
- **Small edits:** a material, the camera or an object changes, and the picture is rendered again. With a denoiser at 16
  samples, and in the full mode also where the engine reaches its denoised error target. The short mode adds 16 samples
  without a denoiser. Bloodshot does not use its setting for many lamps here.
- **Short mode**, for large scenes: no defaults, no filter of Bloodshot on macOS. 256 samples are timed in one
  round, and their error comes from one picture.
- If Bloodshot traces a scene on the processor, that result never stands in the same column as GPU times. For `grid1m` on
  the L4 it is left out.
- Nothing else runs on the machine.

## New versions

A new version of one program may be measured alone, and the results of the other two reused, only if the machine, its driver and system, and the scenes are unchanged. Otherwise all three are measured
again. A new run gets its own folder, and older runs stay as they are. When a run reuses results, its page says which.
