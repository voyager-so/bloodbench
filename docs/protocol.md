# Method and protocol

The rules as they are now. We wrote the first version before timing anything and changed it afterwards; every change is
listed at the end with its reason. Times in that list are UTC, 27 December 2026.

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

## Changes before the first timing

- Cycles became a full contestant instead of only a third opinion. It no longer judges the other two.
- Bloodshot got its extra bounce, after we compared brightness in all engines.
- The first plan had fuller scenes: a product shot, glass, an interior, a night street, instances, leaves, fog, hair,
  motion blur and others. We first cut it down because we wanted to publish the same day. At 08:50 the present simple
  kind of scene replaced it, because plain shapes and materials can be matched exactly. The list then was `spheres`,
  `room`, `lamps`, grids of 1k, 10k and 100k balls, and a camera move.

## New versions

A new version of one program may be measured alone, and the results of the other two reused, only if the machine, its driver and system, and the scenes are unchanged. Otherwise all three are measured
again. A new run gets its own folder, and older runs stay as they are. When a run reuses results, its page says which.

## Changes after the first timing

- **08:53:** the first timed scene, `spheres` on the M4, started. After it:
  - `room` got its black plate, before its own first timing. Without it Bloodshot was 1.2% darker, because its lamp absorbs
    light that comes back.
  - Bloodshot's converged picture shared two seeds with its test pictures. It was made again with other seeds.
  - The denoised targets were cut to 3% and 2% (about 09:35), because the converged pictures were only certain to about 0.6%.
- **About 10:45,** after a check of the method on `spheres`. Everything timed until then was replaced:
  - The clamps on bright samples were turned off. The engines ship with different ones (10 on bounced light in vork and
    Cycles, 18 on the brightest paths in Bloodshot), and they decided the error below about 1%.
  - The number of denoiser passes became part of the comparison: Cycles also with one pass, Bloodshot also with three.
    Before, engines with one and with three passes stood side by side.
  - Adaptive sampling and light resampling were dropped. On `spheres` they were never the fastest way to a target in any
    engine, and they took most of the time. For scenes with many lamps we corrected this at 12:15.
  - The defaults were measured for all three engines.
  - The noise of the converged picture is subtracted, and the converged pictures on the L4 got four times the samples. With that,
    1% became a denoised target again.
  - First pictures use 16 samples and three denoiser passes where an engine has them.
- **About 11:10,** while `room` ran on the M4: the short mode, scenes with 16 and 256 lamps, and `triangles` were added, to show
  what changes with size.
- **About 11:25:** Blender's factory settings are timed in one round only, because one picture of `room` took 161 s on the
  M4. This change came during the first round of that scene. Some scenes had already been timed in three rounds.
- **About 11:40:** we decided to put large scenes first, because we think readers care most about them. `grid1m` was
  added. The scene with 256 lamps, the grids of 1k and 10k balls and the camera move were dropped. What we knew by then:
  - The results of `spheres`, and of `room` on the M4. `room` on the L4 had just been timed (11:23 to 11:36).
  - `lamps` and the grids of 1k and 10k balls had been timed in full on the L4, under the rules replaced at 10:45.
  - Nothing among the large scenes had been timed under the present rules. `lamps` and `grid100k` had been on the list since
    before the first timing. Of `triangles` and `grid1m` only the single pictures that check brightness existed, and that
    check also prints a render time.
- **`room` on the M4:** large files were being copied from the machine while program starts and edits were timed. Those rows
  are measured again.
- **About 12:15,** after `lamps` was timed on both machines: Bloodshot also gets its setting for many lamps in scenes with
  16 lamps or more. We had left it out at 10:45 because it was no help on `spheres`, which has one lamp. An early run on the
  L4 suggested that it helps with many lamps, so leaving it out untested was unfair. (Result on the M4: it helps only in the
  shortest renders, because its candidates are drawn once per picture.) For `lamps` it was timed after the other settings,
  with the plain picture at 16 samples timed again as a check. The scripts here time it together with the others.
- **About 12:45,** after `grid1m` was timed on the M4 and before any edit of a large scene was timed: `lamps`, `grid100k`,
  `grid1m` and `triangles` also get the small edits, at 16 samples, with and without a denoiser, in three rounds. The kept
  sessions of these scenes change nothing but the seed from picture to picture, and vork's lead there comes from its small
  fixed cost. Whether that holds when something changes has to be measured, not assumed.
- **About 13:00:**
  - `lamps16` on the M4: in the first round Cycles was up to 40% slower for some seconds. A file copy had run beside it, so
    we measured Cycles' round again, without a copy. It was just as slow, and we don't know why. This hardly changes the medians
    of three rounds, but it does change its 256-sample pictures, which are timed once, so we do not quote their times. The
    first round of some edits in other scenes was slower too.
  - `triangles` on the L4 got converged pictures of four parts with 1,024 samples, not 4,096. The noise left in them is
    0.16% or less.
  - `grid1m` on the L4: Bloodshot traces it on the processor there, because more than about 279,600 separately placed objects do not fit into
    one GPU buffer of 128 MiB. The scene is timed for vork and Cycles only and shown as a comparison of two, outside the
    counts for all three. We decided this after `grid1m` had been timed on the M4 and `grid100k` on both machines.
- **About 13:15:** after a first picture without caches, vork goes on compiling shaders in the background, which could slow
  down whatever is timed next. None of our logs shows that this happened, so nothing was measured again. From then on every
  engine is started only when no such process is running.
- **After the first publication, about 14:00 to 15:00:**
  - `grid100k` and `grid1m`: our Bloodshot film calculated the places of the balls again for every picture. It now calculates them once, when it starts. Bloodshot alone was timed again, on
    both machines (`grid1m` on the M4 only). On the M4 the first film was timed again beside the new one. Its times to an error target came within 1% of the published ones with a million balls and within 3% (0.006 s at most) with 100,000. On the L4 the repeat came within 1% without a denoiser. So the times of the other two engines stay.
    With the same seed both films give the same picture, pixel for pixel (one seed at 16 samples; on the M4 without a denoiser and with three passes, on the L4 without one and with Bloodshot's own filter), so the errors stay. Rows that save an EXR file on the L4 are still from the first film. Bloodshot's pictures with 256 samples there were timed in three rounds, not once.
  - The film still describes every ball again for each picture. We found no documented call in Bloodshot that takes many copies of a mesh at once or keeps them. vork and Cycles keep the scene between pictures.
  - We tried two other ways on the M4. Bloodshot's mode for single pictures (`--stills`) skips some work per object that its session does. With 100,000 balls that saves about 0.014 s per picture; with a million
    it is about 0.055 s slower than the session. Its first picture is left out in these numbers, and its times are its own report (`read_ns` and `png_ns`), while session times are measured from outside. It can't take a change from outside while it is open, so it is not a match for a kept session, and the tables show the session.
    Handing over finished rows through an undocumented field makes no difference with 100,000 balls and is slower with a million in the session. Both together are the fastest: 0.72 s instead of 0.75 s to 3% error
    with a million balls, where vork takes 0.48 s. With 100,000 balls they reach 5% error in 0.172 s, just before vork with 0.178 s. No other target would change hands.
  - For balls alone Bloodshot has `SphereCloud3D`, a cloud of exact spheres. In a first test on the M4 it needed 0.332 s for a million balls at 16 samples without a denoiser, against 0.787 s with the mesh, and 0.324 s
    against 0.397 s for 100,000. These are other shapes than our meshes, so they are not in the tables. All three can draw exact spheres; we will time that as its own row.
  - `lamps`: Bloodshot's light tree was switched off on the M4 (`BLOODSHOT_LIGHT_TREE=0`) to see whether it explains the noise on the L4, where Bloodshot has none. The error at 64 samples rose from 3.4% to 15.8%
    (16.6% on the L4), at 16 samples from 7.4% to 30.5% (32.0% on the L4).
  - Memory on the L4 was measured again with the settings of the timings.
- **About 16:40:** `spheres` on the M4 was timed again with all three programs, because Bloodshot's first picture with 4 samples and one denoiser pass had been about 0.1 s slower than the second in every round. The cause is
  unknown. The jump did not appear in two runs from a new folder, nor in this repeat, so its six timings of that setting are replaced. Of the other 54 settings, 52 came within 3%. The two exceptions are not in the comparison at equal error:
  Blender's factory settings, timed once (20.2 s instead of 16.6 s), and Bloodshot's program start. That took 2.2 s in two of the three rounds and 0.58 s in one, where the published rounds took 0.56 to 0.57 s. We keep the
  published value, which is its faster one; a new installation can show the slower one.
