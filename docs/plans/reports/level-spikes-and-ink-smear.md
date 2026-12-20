# Level spikes, the floor patches and level 3's speed   (2026-12-19)

Side task of T22c's close-out (the user check, `t22c-play`). Branch `task/level-spikes-and-ink-smear` from
`task/T22c-order-thread` (`aa24bb18`), not pushed. Deck runs: `lse-prep`, `lse-prep2` (shader preparation over SSH),
`lse-a`-`lse-e`, `lse-f1` (Gaming Mode, the shortcut, `steam_launch.sh --env … --user-from ~/raiders/work/lse/seed`, a copy of the
save `t22c-play` ended with). Logs and frame times in `work/runs/` only.

**Short answer.**
- **Problem 2, the skipped dispatch: found and fixed in the lowering, but the picture is not right yet.**
  - The dispatch is compute program **`048439bbb2371e35`** (8×10×1). The Ampere → Maxwell lowering refused one
    instruction, `IMAD R16, RZ, RZ, -c[0x3][0x8]`, so the program was never made (**verified**).
  - With the fix it is made and dispatched every frame. The **floor patches** the user saw in level 3 come from it:
    - **pure black** with its dispatch left out (`lse-b`);
    - **a flat colour** with it running (`lse-a`). Both by the user's eye: the program's output is still wrong.
  - So T21's "black patches on the ground" (`level-lag-and-smear.md` A2) are this program's (**verified**: the A/B).
  - The **smearing** on ramps and platforms is the same in A and B (user), so it is not this dispatch's.
  - Whether the patches are the ink on the floor is **inferred** (what the program reads and writes, and where they show).
    The screen effect for standing in enemy ink was not reported in either run (**unknown**).
- **Problem 1, the spikes: half were first visits, the rest are texture uploads.**
  - In `t22c-play`, most play spikes came with bursts of programs used for the first time: 706 pipelines compiled in play,
    678 waits, **4.6 s** in all.
  - With warm caches (`lse-a`, `lse-b`) those bursts are gone: 14 and 23 pipelines compiled, waits 263 ms and 0.2 ms
    (**verified**).
  - What is left is mostly texture upload work on the replay thread, plus two frames whose cause is **unknown**:
    - new textures uploaded on the CPU in one frame (54-240 ms);
    - whole re-uploads of large textures the CPU wrote into (an 85 MB 8192×8192 one);
    - two frames right after bursts of program creates.
- **Problem 3, level 3 at 40-50 fps:** the extra replay time goes with the game's **4,200-7,300 inline uniform updates a
  frame** there (850-2,200 elsewhere). The draw path's own uniform lookups are not it. A CPU profile in level 3 is the
  next step.

## Problem 2: program 048439bbb2371e35

### Which program and why (verified, `t22c-play` log)

- Line 58307: `NVN2 program 048439bbb2371e35 (stage 5) does not lower at +0x90: native multiply wide addend mode (native
  op 0x624, ff107624 80c00200 078e02ff 000fe400)`.
- Line 58308, right after it: `rejected compute 0000000000000000 … grid 8x10x1`.
  - The code key is 0 because a refused stage gets no code record (`compute_code_key`, `vk_shader.cpp`).
  - This is T21's "code 0" dispatch.
- The 41 "skipped draws" were 41 statistics windows of about one skip a frame at `vk_draw.cpp:14095`. They fell in two
  stretches of the levels (windows 294-314 and 351-367).
- M3 had listed it already (`M3-shaders.md` §2, class 3), with fragment program `20a0a678e82aff5a`.
- **What it touches** (the rejected line):
  - images: an R32F 61×73 one (the grid's size at 8×8) and two RG16F 256×256 ones;
  - a texture: R16 256×256;
  - five storage buffers and two uniform buffers.

### The instruction

- **Decoded by the lowering's own decoder** (**verified**):
  - opcode 0x624, form 3: c is the constant buffer (`operand()`);
  - destination R16, a = RZ, b = RZ;
  - c = c[3][0x8] (bank bits 54-58 = 3, offset bits 38-53 = 8);
  - bits 62-63 = 2, and bit 73 is set (signedness, which does not matter for a zero product).
- **Bit 63 is read as the negation of a constant-buffer operand** (**inferred**):
  - for a cbuf operand the lowering's decoder reads bit 62 as abs and 63 as neg (`lower_to_maxwell.h`, `operand()`);
  - the register IADD3 refuses bit 63, as its negation.
  - Mesa's NAK encoder, which M3 cited for the opcode, could not be read to confirm: gitlab.freedesktop.org refused the
    automated fetch.
- **Why it was refused:** the 0x424/0x624 multiply branch refused any of bits 62-63.

### The fix and the test

- **Commits:** `1fdbb10d` (the test, failing on the parent at its first `CHECK(r)`) and `57a8adcb` (the fix).
- **The fix** (`lower_to_maxwell.h`, marked `(raiders)`):
  - bit 63 on 0x624 negates the addend: the constant into R252, then `R252 = RZ - R252` (Maxwell IADD, bit 48 negates B),
    then the low multiply as before;
  - bit 62 stays refused.
- **The test:** `tests/test_lower_imad_negated_constant.py`, PASS. It checks:
  - the game's instruction, a register product with a negated constant, and the same without negation (no negation
    emitted);
  - that bit 62 (with and without 63) is still refused.
- **Offline, M3's four refused stages** (`nx2/lower_test.py work/lowfail_all 0`, the dumps copied from the Deck into
  `work/`): `4 programs, 2 lower, 2 fail; 2 native call linkage mode (op 0x944)`. Both IMAD programs now lower; the CALL
  class (M3's class 4) is untouched.
- **The fix moves the translator stamp** (`nx2/translator_files.py`: every file under `gpu/vk/eden`). The program cache was
  dropped at the next start (`lse-prep`: `0 program keys kept`).

### On the Deck (verified)

- **Build:** `scripts/deck/build.sh --no-sync A64_HOT_FUNCS=… A64_HOT_CHUNK=1 RX_PGO=…/raiders_pieces.prof`, exit 0, lift
  290 s. Hot flags `006be0dfa5`, as T22c's. The synced `lower_to_maxwell.h` md5 is the Mac's (`c5397bb9…`).
- **Preparation:**
  - `lse-prep` prepared nothing. There was no `longshot_shaders.bin`: the census seed was still under its Hookshot name,
    `hookshot_shaders.bin` (21,648 programs, 26,595 stages).
  - It was copied to the new name (the old file kept).
  - `lse-prep2`: `prepared 21648 shader programs (38103 new, 20 failed …) in 49.6 s`, against M3's 38,102 and 21: one more
    program translates. No `does not lower` line.
- **`lse-a`, the fix on:**
  - `program life: first dispatch … program ready pipeline compiled ms 13.90 key 048439bbb2371e35`;
  - 0 `skips a frame by` lines, 0 rejected compute, 0 device lost.
- **`lse-b`** (`RX_VK_SKIP_PROG=cffdbb02c4dfbd39,048439bbb2371e35`):
  - the program is made and its dispatch left out (`… pipeline none … key 048439bbb2371e35`);
  - 0 device lost.
  - The switch replaces Raiders' default list (`raiders_skip.h`), so `cffdbb02…` (the level-load GPU hang) stays in it.
- **The picture** (the user, level 3):
  - A: "spots on the ground … a flat colour that does not look correct, and they still smear a bit";
  - B: "pure black, then they looked glitchy and smeary the rest of the time";
  - level 2: the smearing in the same places in both.
- **Speed:** the dispatch costs nothing measurable (level 3 at 42-50 fps in A, 40-50 in B).

### The floor patches, followed further (runs `lse-ir`, `lse-c`, `lse-d`)

**Bit 63 is a negation (inferred, from the lowering's own working code).**
- The same IMAD form with a uniform register in place of the constant is lowered with bit 63 as the negation:
  `case 0xe24` in `lower_to_maxwell.h`, `"RZ, RZ, -UR4"`, emitted the same way. IADD3's cbuf form (0xa10) takes bit 63 the
  same way. Both run in many of the game's programs that are drawn right.
- Mesa's NAK encoder could not be read: gitlab.freedesktop.org refused the automated fetch, and the GitHub path tried
  returned 404.

**What the program does** (`work/lowfail_all/5_048439bbb2371e35.bin`, listed with the lowering's own opcode names):
- a max filter over a (2N+1)² neighbourhood of a 256×256 R16 texture, N = c[3][8], starting from 0;
- one `SUST` per texel of the 61×73 R32F image.
- R16 = −N is the loop's start (+0x190, +0x1f0), compared with +N (+0x0d0, +0x500, +0x590). So the negation is what the
  program needs (**inferred**).

**Its translation** (`lse-ir`: a headless `--prepare-shaders` with `RX_VK_NO_PROGRAM_CACHE=1 RX_VK_PREPARE_AGAIN=1
RX_VK_IR=048439bbb2371e35`; the program cache's md5 and the real save unchanged):
- **The IR** has `INeg32(GetCbufU32 #3, #8)`, the loop's `SGreaterThan(-N, N)`, `ImageSampleExplicitLod … #0` (LOD 0)
  and `FPMax32`.
- **The SPIR-V** (`spirv-val`) fails only the uniform-buffer array stride rule, which the renderer's
  `uniformBufferStandardLayout` use allows.
- **One oddity:** this variant declares the R16 texture as `OpTypeImage %u32` and bitcasts the samples to float.
  Vulkan leaves that undefined for a normalized format. Whether AMD returns the float bits anyway, and whether the variant
  used in play (`000d9900000b8e57`) does the same, is **unknown**.

**Its input and output as replayed** (`lse-c`, two frame dumps 20 s and 30 s apart in level 3; `RX_VK_DUMP_FILE` touched
by a watcher on the Deck, `RX_VK_DUMP_SAMPLED`, `RX_VK_DUMP_ONLY_W=61,256`; pictures in `work/lse/dumps/`):
- **The chain:** six compute dispatches each frame:
  - `1564f77afaf43c7f` writes an RG16F 256×256 image and the R16 256×256 #3350;
  - `2c9edf45…`, `4a7a7b8f…`, `e0aa5267…` and `78dc376d…` follow, the last feeding `1564f77a…`'s next frame (a ping-pong);
  - `048439bbb2371e35` reads #3350 and writes #3304.
- **The input #3350 is varied:** red 64-255.
- **The output #3304 is varied, not flat:** 198 and 253 distinct values (**verified**). Bands of exact zeros run along its
  edges: 7-9 columns on the right, rows at the bottom or top. They move between the dumps, as a window that follows the
  camera past the field's edge would (**inferred**).
- **So the program now does its job.** The flat colour is downstream.

**Who reads it** (`lse-d`, two dumps in level 3, with `RX_VK_DUMP_SAMPLED` and `RX_VK_DUMP_EACH` for the reader; pictures
in `work/lse/dumps_d/`):
- **Draw program `7d9b56e756e73f2c`** renders a 384×216 layer from:
  - our map;
  - the wave texture;
  - **#2921**, a 61×73 R32F map with 15 distinct values (a stepped height grid);
  - **#2956**, a 61×73 R8 map with 7 distinct values (an outline of the level);
  - a 384×216 R16F depth made from the scene's depth by `25ee961b11ca14bd`;
  - a 128×128 R8 texture and two 2048×2048 ones.
- **Nothing on the GPU writes #2921 or #2956** in the dumped frames. They are the game's own data and are not empty
  (**verified**), so "the CPU maps stay empty" is ruled out.
- **The layer** (#3330) is a dim grey band across the screen with dark silhouettes over it: a low-resolution mist or
  shallow-surface layer (**inferred**).
- **The upscale:** draw `e5168f0386398e2e` brings it to 768×432 with a depth-aware upscale. It reads a 768×432 R16F depth
  (#3322) and the 384×216 one (#3324).
  - A wrong or stale depth there would bleed the layer across geometry edges, which would look like smearing on ramps and
    platforms (**inferred**).
  - The 768-wide targets were left out of the dump (`RX_VK_DUMP_ONLY_W`), so the upscale's result is **unknown**.

**The upscale and the scene** (`lse-e`: two dumps with `RX_VK_DUMP_EACH=7d9b56e756e73f2c,e5168f0386398e2e`,
`RX_VK_DUMP_ONLY_W=384,768,1536`; pictures in `work/lse/dumps_e/`):
- **The dump shrinks every picture to 320 px wide** (`RX_VK_DUMP_W`, `vk_dump.cpp`), so sizes compare nothing.
- **The upscaled layer #3373** matches the layer it reads: mean 5.6 against 5.7, 54 distinct values each. It is a faint
  haze, like the layer.
- **The two depths it reads** (#3366 at 768×432, #3368 at 384×216, R16F) hold small values: 0-3 of 255 in the dump.
- **Adding the layer to the scene barely changes it:** #3363 has mean 32.8 before (step 058) and 31.6 after (step 070).
- **The scene already shows dark, flat bluish blobs on the floor** at the first point the dump saves it (step 016, inside
  the main scene pass), before any step of the mist chain. If those blobs are the spots the user means, they are painted
  inside the main scene pass, not by the mist layer (**unknown**, pending the user's look at
  `work/lse/dumps_e/dump_5171/058_…png`).
- **How that fits A against B is open:**
  - with `048439bbb2371e35` left out, the spots were "pure black"; with it, a flat colour;
  - so either something in the scene pass also reads the max map, or the spots the user means are the mist layer's after
    all (**unknown**).

**The floor blobs are the level's ink** (the user confirmed the blobs in `lse-e`'s step 058 picture are the spots):
- **Before the scene, three draws update 6400×6400 maps** (`lse-e` dump log):
  - `6efa4b1e6c2c395b` writes an RG16F map (#1796);
  - `02640cd546ff974b` writes an RG8 **signed** map (#1799) from #1796. That is the usual format for normals: the ink's
    relief (**inferred**);
  - `7aaac42e0a5689b5` and `bde1247ec233e52b` paint the RG8 coverage map #1793 **while sampling it**, with 32×32 brush
    textures: one draw in the first dumped frame, six in the second.
- **The scene draws that read the ink maps** (#1793 as `R8G8_UNORM`, #1799 as `R8G8_SNORM`) are `0befcd09f4bf61f2`,
  `d5f6e97c79fc244e` and `c962e58f0dcc308f`: the floor's materials (**inferred**).
- **Nothing else draws from the mist chain's images:** in the dump only the mist draw reads them. So how the A/B of
  `048439bbb2371e35` changed the blobs (black against flat colour) is **unknown**.

**Tried and reverted: a barrier between ink-painting draws** (`RX_VK_SELF_SAMPLE_SPLIT`, commits `edc1ac05`, `654d33e3`,
reverted in `de02d858`, `5159f173`):
- **The finding:** in the second dumped frame, three draws painting #1793 shared one pass (the same dump step, 020) with no
  barrier. `draw_hazards` leaves a draw's own targets out of the hazard (`samples & ps.written & ~writes`).
- **The change:** a draw sampling a target an earlier draw of its pass wrote got a pass of its own, its own targets
  included.
- **`lse-f1`** (Gaming Mode, the change on):
  - **The picture:** the blobs still looked wrong and still smeared (the user).
  - **The speed:** the hub ran at **15-36 fps** in its first minute, against 52-60 in `lse-a`. Level 3 ran at 47-49.
  - **Caches warm** (`compiled 0` in play, the pipeline cache files read), so the cost is the extra passes. They hit small
    targets too, such as the 153×86 passes of `f3f1dd8e6e47d09a` and `5f041c9647f10cb4`, not only the ink map.
- **Reverted:** the tree equals `e430adc1` in `gpu/` and `tests/`. The Deck was rebuilt from it (exit 0, hot flags
  `006be0dfa5`, `vk_draw.cpp` md5 `f3cb174b…` on both machines).
- `lse-f2` (the old rule) was not run: it is the behaviour of every earlier run.

**Not settled:**
- whether the Deck's driver renders and blends into `R8G8_SNORM` as the game expects. `vulkaninfo` prints nothing over
  SSH. If negative values were lost, the ink's normals would lose their relief (**unknown**);
- how the floor materials above read the ink maps.

### Why the patches still look wrong (unknown; candidates, not tested)

0. **Narrowed by `lse-c` and `lse-d`.** The program's input, its output and the reader's other maps are all plausible. What
   is left is the reader's layer itself or its depth-aware upscale and blend (`e5168f0386398e2e` and after). Candidates 1-3
   below are kept for the record; 1 and 3 are unlikely now.

1. **The negation's meaning.** If bit 63 is not a negation here, R16 is −c instead of c, which could make the output flat.
   - Settles it: an Ampere reference for IMAD's cbuf modifiers (NAK's `sm70_encode.rs` read locally, or nvdisasm on the
     dumped stage);
   - or a Deck A/B with the negation dropped. That needs a translator switch inside `translator_stamp`.
2. **Another instruction of the program** lowered or translated wrongly. Its stage dump is
   `work/lowfail_all/5_048439bbb2371e35.bin`, 1,536 bytes, so about 96 instructions to check by hand.
3. **Its inputs or outputs as we replay them:**
   - the 61×73 R32F image and the RG16F pair (a format, a view, or a ping-pong written in another frame);
   - or whether the draw that reads its output sees this frame's results.

## Problem 1: the spikes

| Run | Caches | Length | Frames ≥ 50 ms | ≥ 100 ms | Pipelines compiled in play | Waits |
|---|---|---|---|---|---|---|
| `t22c-play` | as left by T22c | 1,040 s | 110 | 41 | 706 | 678 (4,611 ms) |
| `lse-a` | warm (after `t22c-play`) | 547 s | 74 | 29 | 14 | 39 (263 ms) |
| `lse-b` | warm | 400 s | 43 | 15 | 23 | 1 (0.2 ms) |

(**verified**, `frames.csv` and the census lines. The runs differ in route and length, so the spike counts are not an A/B.
`lse-a` and `lse-b` also had `RX_VK_LOG_PROGRAM_LIFE=1 RX_VK_PROF_FINE=1`.)

- **In `t22c-play`** (spike windows, scratch script `spikes.py`):
  - play spikes of 96-801 ms came with 13-56 programs used for the first time, and 0.3-0.5 pipeline waits a frame
    (2-3.5 ms a frame on average);
  - others came with frames of 96-126 ms of CPU texture uploads (230-310 MB).
- **In `lse-a`**, of the 19 windows with a frame of 100 ms or more:
  - **New textures uploaded on the CPU** in one frame, 54-240 ms: 14.9, 33.6, 52.0, 87.3, 306.4, 315.8 and 466.3 s, e.g.
    `a frame's uploads took 134 ms: on the CPU 307 (273.8 MB …)`.
  - **Whole re-uploads of textures the CPU wrote into**, 4 windows: an 8192×8192 NVN 0x4b texture (85 MB) and a
    4096×4096 NVN 0x50 one (21 MB) each time, e.g. `re-uploaded (its memory was written; flags 0): what the CPU wrote,
    87376 KB of it`.
    - The submit with it: `slow submit: 189.9 ms: … descriptors 114.0 texture lookups 85.9 uploads 101.1`.
    - The same 3 textures, 29 times, in both runs.
  - **Two frames right after bursts of program creates** (`in_load 0`, thread `SceneLowPriority`): 510 ms after 88 creates,
    459 ms after 243.
    - Our side of the creates is small: 3.3 and 9.7 ms read, and 983 ms over the 33,752 creates of the run.
    - In the same window `GeneralFormatAsync_ … waited 98-140 ms for a core` (vcores).
    - What takes the 0.5 s is **unknown**.
- **Not changed here.** Each of these needs its own fix and its own measure (below).

## Problem 3: level 3

| | Level 3 (`lse-a` 150-240 s; `t22c-play` 630-840 s) | Level 2 (`lse-a` 480-540 s) | Other play (`t22c-play`) |
|---|---|---|---|
| fps (30 s medians) | 42.4-46.2; 38.7-48.4 | 48.2-50.5 | 56-60 |
| draws a frame | 1,070-1,580 | 1,400-1,530 | 750-1,350 |
| ub updates a frame | **4,200-7,300** | 2,180-2,230 | 850-2,000 |
| replay submit, ms | 13.1-17.1 | 13.0-13.5 | 7-10 |
| GPU time, ms | 10.2-12.2 | 9.5-10.1 | 5-11 |

- **A fit over `t22c-play`'s 445 play windows:** submit ≈ 1.95 ms + 4.83 µs a draw + 1.14 µs an update. The correlation of
  submit with ub updates is 0.81 (**inferred**: a fit).
  - At level 3's 5,000 updates that is about 5.7 ms, against about 2 ms elsewhere.
  - `lse-b`: 2.76 + 3.38 µs + 1.33 µs, correlation 0.82.
- **`RX_VK_PROF_FINE` in `lse-a`:** the draw path's sections are about the same in both levels:
  - user uniform buffers 0.65-0.87 ms in level 3 against 0.45-0.59 in level 2;
  - bind descriptors 0.3-0.6 ms, vertex binds 0.2-0.7 ms.
  - So the extra time is outside the per-draw lookups: most likely handling the update packets themselves
    (`flush_ub_updates`, `stream_copy`, the shadow's writes), which T22c's profile put at 7.4% on the hub route
    (**inferred**).
- **GPU time stays under 16.7 ms**, so the CPU replay is the limit (**inferred**).

### The level-3 CPU profile (`lse-e`, verified)

**The run:** the sampler (`HOS_SAMPLE_ALL`) ran for 60 s in level 3, switched on by the watcher 70-130 s after the level
started. The samples are 70 MB in `~/raiders/work/lse/e_all.txt` on the Deck. They were read there with T22c's
`thread_prof.py` and `callees_of.py` against the build's binaries.

**Busiest threads** (`HOS_PROFILE_EVERY=10`, % of a core, level 3):

| Thread | Share |
|---|---|
| `mkw_vk order` (the replay) | 35-52 |
| Presentation Thread | 18-42 |
| `sead::MainThread` (the game) | 28-32 |
| `mkw_vk recorder` | 17-19 |

- About 2.8 cores in all. **No thread is saturated**, so the frame is held by the chain: the game's frame, then the replay
  of it, then the present (as `T22c-order-thread.md` found on the hub route; **inferred** for level 3).

**The order thread:** 1,023 running samples of 3,844.

| Inclusive share | Hub route (`T22c-profile.md`) | Level 3 |
|---|---|---|
| `replay` | 86.2% | 92.3% |
| `draw` | 60.2% | 49.3% |
| `split_part` | 9.8% | **20.4%** |
| `flush_ub_updates` | 7.4% | **16.8%** |
| `gpu_buffer_bind` | 9.3% | 13.5% |
| `build_descriptors` | 18.0% | 10.8% |
| libc (leaf) | 20.2% | 20.0% |

- **Under `flush_ub_updates`:**
  - **62.1% is `gpu_buffer_bind`:** the Vulkan buffer behind each update's address, and whether the GPU wrote there;
  - 17.5% is `stream_copy`, the bytes themselves;
  - `ub_batch_emit` and `ub_batch_add` take 6.8% and 6.2%.
- **So level 3's extra replay time is mostly per-update address lookups, not copying.** One lookup per run of updates to
  the same buffer, rather than one per update, is the concrete lead. Its gain is bounded by about half of
  `flush_ub_updates`' 16.8% of the replay (**inferred**).

### Fog and distant scenery (the user's question)

- **GPU (verified):** the GPU works 10-12 ms a frame in level 3, against a 21-25 ms frame. The fog layer is drawn at
  384×216. Drawing the fog or the distant scenery is not what holds the frame rate.
- **CPU (inferred):** the level's content can still cost CPU time. Every object the game draws sends uniform updates, and
  level 3 sends 2-3 times the other levels' (above). Distant scenery or fog volumes may be part of that, but which game
  objects send them is **unknown**. The profile shows where our time goes, not which objects cause it.

## What is left (the next steps, by problem)

1. **The floor patches (problem 2):** the program's images are done (above). Next, one dump run in level 3 with
   `RX_VK_DUMP_EACH=e5168f0386398e2e` and `RX_VK_DUMP_ONLY_W=384,768,1536`:
   - the upscaled layer;
   - the two depths it reads, and which frame wrote each;
   - the blend onto the scene.
   That shows whether the layer turns flat or smears in the upscale. (Done in `lse-e`: the layer and its upscale are a faint
   haze, and the scene already has flat floor blobs before them. The user confirmed the floor blobs; they are the ink: the ink-map draws and the floor
   materials are named above. A barrier between ink-painting draws was tried and reverted (no change to the blobs, the hub
   at 15-36 fps). Next: check `R8G8_SNORM` rendering on the Deck (`vulkaninfo` in Desktop Mode); dump the 6400×6400 maps
   (#1793, #1799) to see whether they hold the ink's coverage and relief; then the floor materials' translation.)
   - **A Deck watcher must run as `systemd-run --user`.** SteamOS sets `KillUserProcesses=True`
     (`/etc/systemd/logind.conf.d/killuserprocesses.conf`), so a script started over SSH dies when the session ends,
     `disown` and `setsid` alike. The first `lse-d` took no dump for this reason.
2. **Problem 3:** done in `lse-e` (above). Next: in `flush_ub_updates`, find the buffer once per run of updates to the same
   buffer, not per update. Measure it behind a switch in one build: a level-3 run each way.
3. **Problem 1:**
   - **Re-uploads:** upload only the written part of a large texture (the 85 MB re-upload) instead of all of it. Whether the
     write tracking has the range is **unknown**: read `vk_texture.cpp`'s re-upload path first.
   - **New-texture uploads:** spread a frame's CPU uploads of textures not drawn yet across frames, as the ASTC budget
     already does.
   - **The two create-burst frames:** `HOS_THREAD_TIMES` or the sampler at such a moment.
4. **The smearing on ramps and platforms:** not this dispatch's (A = B). It is still T21's open item B.
5. **For T24:** a translator change with no `longshot_shaders.bin` beside the game makes `--prepare-shaders` do nothing,
   and every program is translated in play. The Deck's build folder had only `hookshot_shaders.bin`. A shipped game folder
   needs the seed under its new name (**verified** here; what `make_game.py --full` writes is **unknown**).
6. **Upstream (T25):** the IMAD fix is generic (the lowering is Longshot's). It is a candidate once problem 2's picture is
   right.

## Commands

| Command | Output (abridged) | |
|---|---|---|
| `.venv/bin/python -I -B tests/test_lower_imad_negated_constant.py` | before the fix: `FAIL:24 r`; after: `PASS: IMAD with a negated constant-buffer addend …` | met |
| `.venv/bin/python -I nx2/lower_test.py work/lowfail_all 0` | `4 programs, 2 lower, 2 fail; 2 native call linkage mode (op 0x944)` | met |
| `LONGSHOT_VULKAN_HEADERS=/opt/homebrew/include LONGSHOT_SPIRV_HEADERS=/opt/homebrew/include .venv/bin/python -I -B tests/run_all.py --jobs 4` | `939 passed, 63 failed, 23 skipped in 1309 s` (`work/lse/suite2.log`). Against `work/t22c/picks/suite6.log` (938, 63, 23): one more pass (the new test), and the failing test files are the same 59, none new, none gone | met |
| `scripts/deck/build.sh --no-sync …` | exit 0, `build (lift): 290 s`, `/home/deck/raiders/work/sa/build/longshot` | met |
| `run.sh lse-prep2 1800 --user-from …/lse/seed --args --prepare-shaders` | `prepared 21648 shader programs (38103 new, 20 failed …) in 49.6 s` | met |

- **The real save:** `save.dat` md5 `6030255b7a97b10397ffb41148fad20c` before the build, after each preparation and `lse-ir`, after `lse-c`, `lse-d`, `lse-e`,
  `lse-a` and after `lse-b` (**verified**). Every run used a copy of `~/raiders/work/lse/seed`.
- **Not in git** (`work/lse/`, scratchpad): the build and suite logs, and `spikes.py`, `windows.py`, `reup.py`.
- **On the Deck:**
  - `~/raiders/work/lse/`: `a.env`-`e.env`, the watchers, `seed`, `dumps*/`, and `e_all.txt` (the 70 MB samples);
  - runs `lse-prep`, `lse-prep2`, `lse-ir`, `lse-a`-`lse-e`;
  - in the build folder: the copy `longshot_shaders.bin`, and `lse-ir`'s `ir_048439bbb2371e35_compute.txt` and
    `spv_048439bbb2371e35.spv`.
- **A first suite run without the header switches** (`work/lse/suite.log`: 847 passed, 59 failed, 119 skipped) is not the
  baseline's command. 95 tests skipped for missing Vulkan and SPIR-V headers; it was run again with them (the row above).
