# Bloodbench

**Results of 27 December 2026: vork 0.9.6, Bloodshot 6b5a676, Cycles 5.3.0 (Blender 5.3.0)**

Three path tracers render the same scenes on the same two machines: [vork](https://github.com/voyager-so/vork),
[Bloodshot](https://github.com/anomalyco/bloodshot) and [Cycles](https://www.blender.org/). We measure how long each takes
to reach the same image error.

**We make vork, one of the three.** We chose the scenes, wrote the scripts and ran the tests. We are not affiliated with
the makers of Blood, Bloodshot or Blender.

[Results page with pictures](https://voyager-so.github.io/bloodbench/) · [Method and protocol](docs/protocol.md) · [Scripts](renderers/) · [Raw timings](renderers/results/2026-12-27_vork-0.9.6_bloodshot-6b5a676_cycles-5.3.0/)

## Who is fastest

Each scene has up to six targets: 10%, 5% and 3% error without a denoiser, and 3%, 2% and 1% with one. This is how often
each renderer got there first:

| | Targets | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 |
| --- | ---: | ---: | ---: | ---: |
| Apple M4 | 38 | 8 | **29** | 1 |
| NVIDIA L4, without a denoiser | 14 | **13** | 1 | 0 |
| NVIDIA L4, with a denoiser | 14 | **14** | not compared | 0 |

- Targets that no renderer reached are not counted.
- The scenes with a million balls and with 16 lamps are only in the M4 row.
- Bloodshot has no Open Image Denoise on Linux, and its own filter runs on the processor there. So with a denoiser, the L4 row is between vork and Cycles only.

**Why Bloodshot loses on the L4:**
- It has a fixed cost of about 0.26 s per picture; at least 0.1 s of that is saving the PNG. A sample in Spheres costs it as much as vork.
- Its Linux version picks lamps without a light tree. With 1,024 lamps and 64 samples its error is 16.6% there, against 3.4% on the Mac. With the light tree switched off, the Mac gives 15.8%.
- On Linux it doesn't use the card's ray tracing hardware. That is probably a further reason in the scenes with many objects or triangles; we haven't tested it.

## Apple M4

Seconds until the error is down to 3% without a denoiser, or 1% with one. Room doesn't get to 3% in any renderer, so it is shown at 5%. The
pictures are 1280 × 720, and the program is already open. Lower is better.

| Scene | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 | vork 0.9.6, denoised | Bloodshot 6b5a676, denoised | Cycles 5.3.0, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 1.89 | **0.87** | 1.68 | 0.48 | **0.21** | 0.28 |
| Room, lit indirectly (5% error) | 17.7 | **6.14** | 5.1% after 11.1 s | 1.04 | **0.47** | 0.70 |
| 16 lamps | 1.73 | **1.37** | not reached | 1.09 | **0.57** | 0.99 |
| 1,024 lamps | 2.95 | **1.25** | 4.75 | 1.03 | **0.45** | 1.30 |
| 100,000 balls | 0.41 | **0.34** | 0.52 | not reached | not reached | not reached |
| A million balls | **0.48** | 0.75 | 1.99 | not reached | not reached | not reached |
| 6.5 million triangles | 0.13 | **0.12** | 0.19 | 0.48 | **0.24** | 0.29 |

## NVIDIA L4

| Scene | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 | vork 0.9.6, denoised | Bloodshot 6b5a676, denoised | Cycles 5.3.0, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | **0.46** | 0.70 | 0.69 | **0.08** | – | 0.11 |
| Room, lit indirectly (5% error) | 3.59 | **3.43** | 5.1% after 4.29 s | **0.19** | – | 0.26 |
| 1,024 lamps | **0.81** | not reached | 2.25 | **0.24** | – | 0.59 |
| 100,000 balls | **0.11** | 0.82 | 0.49 | not reached | – | not reached |
| 6.5 million triangles | **0.05** | 0.37 | 0.12 | **0.08** | – | 0.12 |

"Not reached" means not within 256 samples per pixel. The denoised columns show the fastest setting of each renderer: Bloodshot
and Cycles can run Open Image Denoise in one pass instead of three; vork always runs three. On the L4 Bloodshot isn't compared with a
denoiser (–), because its own filter runs on the processor there. [The results page](https://voyager-so.github.io/bloodbench/) has all targets.

## Where each one wins, and why

**Bloodshot** wins most tests on the Mac.
- A sample costs it less there: about 11 ms in Spheres, against 18 ms in Cycles and 25 ms in vork.
- With 1,024 lamps its picture also has less noise at the same number of samples.
- One denoiser pass is enough in most of these scenes, which saves time.
- It loses its lead when a scene has very many objects, because it then needs more time per picture before the first sample: about 0.5 s with a million balls.
  A Bloodshot film describes every copy again for each picture.

**vork** wins the million copies of a ball mesh on the Mac, quick pictures of the other scenes with very many objects or triangles, and almost everything on the L4.
- It needs less than 25 ms per picture on top of the samples, even with a million balls on the Mac.
- Its lead shrinks the longer a picture renders. On the L4 with 256 samples it is between 1.1 and 2 times as fast as Cycles.
- **On the Mac it loses wherever the cost of a sample decides.** At 256 samples without a denoiser it is the slowest of the three in five of the seven
  scenes, including the million balls (7.5 s, against 6.8 s in Cycles and 5.5 s in Bloodshot).
- In Room on the Mac a sample costs it three times as much as Bloodshot.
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

**vork needs more memory than Bloodshot in every scene that both render on the GPU.** Against Cycles it depends:
- **On the Mac** vork needs less in every scene.
- **GPU memory on the L4:** without a denoiser the two are within 3% of each other in Spheres, Room and 1,024 lamps, and vork needs 4 to 14% more in the three larger scenes. With a denoiser it needs 20 to 24% more in every scene.
- **Main memory on the L4:** vork needs less in every scene except Room without a denoiser, where they are about level.

Peak memory on the M4, in MiB, where the renderer and the GPU share one memory:

| Scene | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 | vork 0.9.6, denoised | Bloodshot 6b5a676, denoised | Cycles 5.3.0, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 1,259 | **361** | 6,356 | 1,912 | **1,226** | 7,119 |
| Room | 1,290 | **361** | 6,360 | 1,922 | **1,226** | 7,099 |
| 16 lamps | 1,286 | **359** | 6,336 | 1,940 | **1,224** | 7,087 |
| 1,024 lamps | 1,306 | **363** | 6,452 | 1,962 | **1,227** | 7,215 |
| 100,000 balls | 1,473 | **619** | 6,466 | 2,132 | **1,483** | 7,204 |
| A million balls | 3,483 | **2,754** | 7,844 | 4,145 | **3,561** | 8,528 |
| 6.5 million triangles | 2,877 | **2,001** | 8,273 | 3,502 | **2,863** | 8,984 |

- It is the physical footprint that macOS reports for the renderer and its child processes, the higher of two runs. Each run is a fresh start with three pictures
  at 16 samples and one at 256. Denoised means three passes in all three.
- Our Python is not counted for vork and Bloodshot. In Cycles our small script runs inside Blender and is counted.
- Cycles' 6 GB in a tiny scene may depend on how much memory the machine has (16 GB here). Don't read it as the least it needs.

Peak GPU memory on the L4, in MiB:

| Scene | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 | vork 0.9.6, denoised | Bloodshot 6b5a676, own filter | Cycles 5.3.0, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 1,241 | **600** | 1,276 | 2,065 | **600** | 1,672 |
| Room | 1,253 | **600** | 1,274 | 2,065 | **600** | 1,670 |
| 1,024 lamps | 1,241 | **600** | 1,272 | 2,065 | **600** | 1,668 |
| 100,000 balls | 1,497 | **600** | 1,316 | 2,065 | **600** | 1,712 |
| A million balls | 1,921 | – | **1,684** | 2,489 | – | **2,080** |
| 6.5 million triangles | 1,759 | **1,044** | 1,690 | 2,583 | **1,044** | 2,076 |

Peak main memory on the L4, in MiB:

| Scene | vork 0.9.6 | Bloodshot 6b5a676 | Cycles 5.3.0 | vork 0.9.6, denoised | Bloodshot 6b5a676, own filter | Cycles 5.3.0, denoised |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Spheres | 617 | **505** | 692 | 738 | **574** | 784 |
| Room | 697 | **505** | 688 | 772 | **574** | 781 |
| 1,024 lamps | 641 | **505** | 807 | 761 | **577** | 897 |
| 100,000 balls | 702 | **632** | 819 | 818 | **703** | 909 |
| A million balls | **1,486** | – | 1,943 | **1,617** | – | 2,002 |
| 6.5 million triangles | 1,067 | **1,005** | 2,326 | 1,156 | **1,076** | 2,413 |

- These are the same runs as on the Mac: a fresh start with three pictures at 16 samples and one at 256, with the settings of the timings, the higher of two runs.
- GPU memory is what the driver counts for the processes of a renderer. Main memory is the sum over its processes, with shared pages divided between them (PSS).
- vork and Cycles run three denoiser passes on the GPU. Bloodshot's own filter runs on the processor there, so its GPU memory doesn't change.
- Bloodshot has no numbers for the million balls, because it renders them on the processor by default there.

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

## New versions

Every run has its own folder in [renderers/results](renderers/results/), named by date and versions. New runs are added beside the old ones, and the results page shows the newest. [How to add a run](renderers/README.md#add-a-run)

## Limits

- **We made all the scenes.** They are simple in shape and material, so that all three renderers can show exactly the same thing. Glass, fog, hair, textures and motion blur are not tested.
- **We know vork better than the other two** and may have missed a better setting for Bloodshot or Cycles.
- Each renderer is measured against its own converged picture. They agree closely, except in scenes with many small edges, where Bloodshot's differs
  from the other two by 1.2% (1,024 lamps), 2.4% (100,000 balls) and 3.2% (a million balls), probably because of its narrower pixel filter.
- One machine of each kind, three rounds. Pictures with 256 samples of the large scenes were timed once.
- Loading and compiling for the very first time on a fresh machine is not measured.

## Repeat it

After the installation it is one command per machine:

```sh
venv/bin/python run.py config-mac.json      # on a Mac with Apple Silicon
venv/bin/python run.py config-linux.json    # on Linux with an NVIDIA card
```

[renderers/README.md](renderers/README.md) explains the installation.

Something wrong, or a renderer used badly? Please open an issue. Better settings are welcome for all three.

## License

Scripts, scenes, pictures and data in this repository: [MIT](LICENSE). vork, Bloodshot, Blood and Blender are not
included and have their own licenses.
