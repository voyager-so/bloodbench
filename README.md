# Bloodbench

Three path tracers render the same scenes on the same two machines: [vork](https://github.com/voyager-so/vork),
[Bloodshot](https://github.com/anomalyco/bloodshot) and [Cycles](https://www.blender.org/). We measure how long each takes
to reach the same image error.

**We make vork, one of the three.** We chose the scenes, wrote the scripts and ran the tests. We are not affiliated with
the makers of Blood, Bloodshot or Blender.

[Results page with pictures](https://voyager-so.github.io/bloodbench/) · [Method and protocol](docs/protocol.md) · [Scripts](renderers/) · [Raw timings](renderers/results/)

## Who is fastest

**We are measuring the two ball scenes again.** Our own Bloodshot film for them did extra work that isn't rendering: it calculated the place of every ball again for each picture. Bloodshot's times for 100,000 and a million balls, and the counts that include them, will probably change in its favour.

Each scene has up to six targets: 10%, 5% and 3% error without a denoiser, and 3%, 2% and 1% with one. This is how often
each renderer got there first:

| | Targets | vork | Bloodshot | Cycles |
| --- | ---: | ---: | ---: | ---: |
| Apple M4 | 38 | 8 | **29** | 1 |
| NVIDIA L4, without a denoiser | 14 | **13** | 1 | 0 |
| NVIDIA L4, with a denoiser | 14 | **14** | not compared | 0 |

- Targets that no renderer reached are not counted. The easy targets with a denoiser are often met by the same picture with one sample, so that picture
  counts more than once.
- The scenes with a million balls and with 16 lamps are only in the M4 row.
- Bloodshot has no Open Image Denoise on Linux, and its own filter runs on the processor there. So with a denoiser, the L4 row is between vork and Cycles only.

**Read the L4 rows with care.** Bloodshot's first public version is a few days old. What we measured there:
- In Spheres a sample costs it as much as vork. It loses because of a fixed 0.26 s per picture. At least 0.1 s of that
  is saving the PNG.
- With 1,024 lamps its picture is far noisier than its own on the Mac: 16.6% error against 3.4% at 64 samples.
  On the Mac it picks lamps with a light tree, which weighs distance and direction. Its Linux version has none. That is very likely the reason; we have not tested it.
- On Linux it does not use the card's ray tracing hardware. We think that is a further reason in the scenes with many objects or triangles, but we have not tested it.

## Apple M4

Seconds until the error is down to 3% without a denoiser, or 1% with one. Room doesn't get to 3% in any renderer, so it is shown at 5%. The
pictures are 1280 × 720, and the program is already open. Lower is better.

| Scene | vork | Bloodshot | Cycles | vork, denoised | Bloodshot, denoised | Cycles, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 1.89 | **0.87** | 1.68 | 0.48 | **0.25** | 0.28 |
| Room, lit indirectly (5% error) | 17.7 | **6.14** | 5.1% after 11.1 s | 1.04 | **0.47** | 0.70 |
| 16 lamps | 1.73 | **1.37** | not reached | 1.09 | **0.57** | 0.99 |
| 1,024 lamps | 2.95 | **1.25** | 4.75 | 1.03 | **0.45** | 1.30 |
| 100,000 balls | 0.41 | **0.35** | 0.52 | not reached | not reached | not reached |
| A million balls | **0.48** | 0.88 | 1.99 | not reached | not reached | not reached |
| 6.5 million triangles | 0.13 | **0.12** | 0.19 | 0.48 | **0.24** | 0.29 |

## NVIDIA L4

| Scene | vork | Bloodshot | Cycles | vork, denoised | Bloodshot, denoised | Cycles, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | **0.46** | 0.70 | 0.69 | **0.08** | – | 0.11 |
| Room, lit indirectly (5% error) | 3.59 | **3.43** | 5.1% after 4.29 s | **0.19** | – | 0.26 |
| 1,024 lamps | **0.81** | not reached | 2.25 | **0.24** | – | 0.59 |
| 100,000 balls | **0.11** | 0.84 | 0.49 | not reached | – | not reached |
| 6.5 million triangles | **0.05** | 0.37 | 0.12 | **0.08** | – | 0.12 |

"Not reached" means not within 256 samples per pixel. The denoised columns show the fastest setting of each renderer: Bloodshot
and Cycles can run Open Image Denoise in one pass instead of three; vork always runs three. On the L4 Bloodshot isn't compared with a
denoiser (–), because its own filter runs on the processor there. [The results page](https://voyager-so.github.io/bloodbench/) has all targets.

## Where each one wins, and why

**Bloodshot** wins most tests on the Mac.
- A sample costs it less there: about 11 ms in Spheres, against 18 ms in Cycles and 25 ms in vork.
- With 1,024 lamps its picture also has less noise at the same number of samples.
- One denoiser pass is enough in most of these scenes, which saves time.
- It loses its lead when a scene has very many objects, because it then needs more time per picture before the first sample: about 0.6 s with a million balls.

**vork** wins the million balls on the Mac, quick pictures of the other scenes with very many objects or triangles, and almost everything on the L4.
- It needs less than 25 ms per picture on top of the samples, even with a million balls on the Mac.
- Its lead shrinks the longer a picture renders. On the L4 with 256 samples it is between 1.1 and 2 times as fast as Cycles.
- **On the Mac it loses wherever the cost of a sample decides.** At 256 samples without a denoiser it is the slowest of the three in five of the seven
  scenes, including the million balls (7.5 s, against 6.8 s in Cycles and 5.6 s in Bloodshot).
- In Room on the Mac a sample costs it three times as much as Bloodshot. We don't know why.
- It has no way to run fewer than three denoiser passes, which costs it about a quarter of a second on the Mac.

**Cycles** wins one target, 100,000 balls at 2% error with a denoiser on the Mac.
- It is faster than vork in Room on the Mac, with and without a denoiser.
- It is ahead of vork with a denoiser in several scenes on the Mac, mostly because it can run a single pass.
- In Room and with the lamps it needs more samples than vork for the same error.
- With a million balls it needs 1.5 s per picture before the first sample.

## How they're built

**vork** is made for AI agents and servers. It splits path tracing into stages with queues of rays between them. It runs on Vulkan and
Metal, and uses the ray tracing hardware where the GPU has it. Between pictures vork can keep the scene on the GPU. Simple edits, such as
moving an object or a light, usually update it in place; others make it set up the scene again. In our scenes with many objects its fixed cost per picture was the
smallest of the three. A material you wrote yourself can need a long shader compile before the first picture.

**Bloodshot** describes whole films in code: timeline, cuts, sound and 3D scenes, written in the language Blood. On a Mac, the path
tracing itself is one Metal program that follows each light path from start to finish, using Metal's ray tracing; extras such as denoising run
separately. On Linux it searches the scene in an ordinary GPU program (WGSL, through wgpu), without the ray tracing hardware. There it keeps all objects in one buffer
of 128 MiB, so above about 280,000 separately placed objects it renders on the processor by default.

**Cycles** is Blender's renderer and by far the most mature of the three. It also splits the work into stages with queues of rays, and runs on
processors and on NVIDIA, AMD, Intel and Apple GPUs. Materials become lists of instructions that a shared program reads, so an ordinary
material edit usually needs no new compile. On NVIDIA cards it uses the ray tracing hardware through OptiX, and on Macs with an M3 or newer through Metal.

## Memory

**vork needs more memory than Bloodshot in every scene.** Against Cycles it depends on the machine: less on the Mac, more GPU memory on the L4.

Peak memory on the M4, in MiB, where the renderer and the GPU share one memory:

| Scene | vork | Bloodshot | Cycles | vork, denoised | Bloodshot, denoised | Cycles, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 1,259 | **361** | 6,356 | 1,912 | **1,226** | 7,119 |
| Room | 1,290 | **361** | 6,360 | 1,922 | **1,226** | 7,099 |
| 16 lamps | 1,286 | **359** | 6,336 | 1,940 | **1,224** | 7,087 |
| 1,024 lamps | 1,306 | **363** | 6,452 | 1,962 | **1,227** | 7,215 |
| 100,000 balls | 1,473 | **608** | 6,466 | 2,132 | **1,473** | 7,204 |
| A million balls | 3,483 | **2,617** | 7,844 | 4,145 | **3,488** | 8,528 |
| 6.5 million triangles | 2,877 | **2,001** | 8,273 | 3,502 | **2,863** | 8,984 |

- It is the physical footprint that macOS reports for the renderer and its child processes, the higher of two runs. Each run is a fresh start with three pictures
  at 16 samples and one at 256. Denoised means three passes in all three.
- Our Python is not counted for vork and Bloodshot. In Cycles our small script runs inside Blender and is counted.
- Cycles' 6 GB in a tiny scene may depend on how much memory the machine has (16 GB here). Don't read it as the least it needs.

Peak GPU memory on the L4, in MiB, without a denoiser:

| Scene | vork | Bloodshot | Cycles |
| --- | ---: | ---: | ---: |
| Spheres | 2,272 | **428** | 1,283 |
| Room | 2,272 | **428** | 1,281 |
| 1,024 lamps | 2,272 | **428** | 1,279 |
| 100,000 balls | 2,272 | **428** | 1,323 |
| 6.5 million triangles | 2,789 | **740** | 1,697 |

- It is the used memory of the whole card, read about every 50 ms during one picture with 256 samples. The card was empty before.
- These runs come from the check of what each renderer really runs on, not from the timings. The renderers still had their usual clamps on bright samples, and vork
  its usual bounce limits. We don't expect either to change the memory much, but have not tested it.
- Main memory is not in it, so the two tables can't be compared with each other.

## Versions

Measured on 27 December 2026.

| | |
| --- | --- |
| vork | 0.9.6 |
| Bloodshot | commit [`6b5a676`](https://github.com/anomalyco/bloodshot/commit/6b5a676769831cd8b230d7186de4006cc06c3e53), built with Blood 0.0.23 |
| Cycles | Blender 5.3.0, on the GPU |
| Mac | Mac mini, Apple M4 with 10 CPU and 10 GPU cores, 16 GB, macOS 26.7.3 |
| Linux | NVIDIA L4, driver 620.70.06, 8 threads of an AMD EPYC 7R13, 30 GB, Ubuntu 26.04.1 |

Bloodshot changes daily, and newer versions may do better.

## Limits

- **We made all the scenes.** They are simple in shape and material, because then all three renderers can show exactly the same thing. Glass, fog, hair, textures and motion blur are not tested.
- **We changed the rules after the first timing,** and some large scenes were added later. The changes are listed in the [protocol](docs/protocol.md) with their reasons.
- Each renderer is measured against its own converged picture. These agree closely in brightness. In the scenes with many small edges Bloodshot's differs
  from the other two by 1.2% (1,024 lamps), 2.4% (100,000 balls) and 3.2% (a million balls). The likely reason is its narrower pixel filter; we have not proven it.
- One machine of each kind, and three rounds for nearly all timings. Pictures with 256 samples of the large scenes were timed once.
- vork is measured as a path tracer here. Its default setting, `std/final`, is not one, and is much further from the converged picture. The results page shows it.
- Loading and compiling for the very first time on a fresh machine is not measured.

**Still to come:** main memory on the L4, small edits of the triangle scene on the L4, and the million balls there for vork and Cycles only, because Bloodshot renders that scene on
the processor when every ball is its own object. Several balls in one mesh might fit; we have not tried that. Two larger scenes, Funfair and Night market, are in progress and have no results yet.

## Repeat it

After the installation it is one command per machine:

```sh
venv/bin/python run.py config-mac.json      # on a Mac with Apple Silicon
venv/bin/python run.py config-linux.json    # on Linux with an NVIDIA card
```

[renderers/README.md](renderers/README.md) explains the installation. We tried the Linux steps once on a freshly rented
NVIDIA L4 with another processor and driver, for the scene Spheres only, and corrected them afterwards. The errors were the same as ours, and
at the errors in the tables above the order was too. At equal samples without a denoiser the times were within 9%. With one, vork was up to 11%
slower, Cycles up to 9% slower, and Bloodshot 10 to 39% faster: its filter runs on the processor, and that machine has a much bigger one.
Two ready-made settings differed more: vork's `std/previs` took 0.028 s instead of 0.016 s, and Blender's factory settings 4.7 s instead of 8.0 s.
We have not tried the Mac steps on a fresh machine.

## Corrections

- **27 December 2026, the two ball scenes:** the results page said that our Bloodshot film calculates the places of the balls when it starts. That was
  wrong. It calculates them again for every picture, inside its timed pictures. We are changing the film and measuring again.
- **27 December 2026, 1,024 lamps:** the results page said that we don't know why Bloodshot's picture is so much noisier on the L4 than on the Mac. Its source gives a very likely
  reason, which is now named above.

Did we get something wrong, or use one of the renderers badly? Please open an issue. Better settings are welcome for all three, and
so are scenes that would change the picture. We will correct the results and say what changed.

## License

Scripts, scenes, pictures and data in this repository: [MIT](LICENSE). vork, Bloodshot, Blood and Blender are not
included and have their own licenses.
