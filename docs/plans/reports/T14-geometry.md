# T14 · Geometry-stage support (2026-11-11)

**Short answer: skipped. The trigger is not met, and you agreed to the skip (2026-11-11).**

- No run so far has drawn a program with a geometry stage.
- So nothing on screen is missing because of a dropped stage, and there is nothing to fix or to skip-list.
- No code was changed.
- The task can be picked up again later. "How to re-trigger" below says when and where to start.

Claims are **verified** (command, file:line or log line named) unless marked **inferred** or **unknown**. The key lists
used here stay in `work/t14/` (copied from the Deck's `~/raiders/work/t12_census/`); none are committed.

## Branch base

- `task/T14-geometry-stage` was first made from `main` at `1a8f381`, which did not yet have T13's last 11 commits
  (`1e0657f`..`67d9a2d`: sessions 2-5 and the code changes `fb24c7f`, `03ae582`, `18218a6`).
- By your choice, T13 was then merged into `main` (`2df50e1`) and this branch was rebased onto it.
- This task changes no code. The evidence below comes from the run logs in `work/runs/`, which were made on the T13
  builds.

## The trigger (from the task file)

A report lists program keys with "dropped stages" that are drawn in normal play, **and** a visible effect is missing or
wrong because of it.

| Source | What it says |
|---|---|
| `M3-shaders.md` §4 | 160 programs have a geometry stage, all in the `Sample` archive, all among the 394 large programs left out of the prepared cache. `seed1` (180 s, to the menu): 0 "dropped stages" |
| `M4-first-frame.md` | "Dropped stages (for T14): None", and "empty in every run" in each session's acceptance table |

**Not met** (verified).

## Evidence gathered here

### 1. The log line would show a geometry draw (verified)

- `program_pick` (`gpu/vk/vk_shader.cpp:2160`) logs `dropped stages` (`:2169-2172`) whenever a graphics program has
  stage 2, 3 or 4. The log cap is 40 lines.
- It runs before the program cache is looked up. It is reached on every first pick of a draw state, through
  `program_for` (`:2149`).
- So a drawn geometry program logs the line whether or not its other stages are cached.
- **Note:** the task's line numbers (`2087-2090`) are out of date. The code is at `2160-2172` now.

### 2. No run drew one (verified)

`grep -c "dropped stages"` over every fetched log, `work/runs/*/hookshot_log.txt`: **0 in all 41 runs**.

The runs include:
- your three windowed play-throughs: `prologue`, `prologue2`, and `prologue3` (a level beaten, the gear menu);
- the title screen windowed (`titlew2`) and headless (`title8`, `titlegate`);
- the steered tutorial run `live1`;
- the hang and ink diagnosis runs: `play1`-`play4`, `ink1`-`ink6`, `occ0`, `occ1`.

### 3. A cross-check by stage key (verified)

A drawn program that is not in the prepared cache is translated in play and logged as
`vk: in play: graphics <key> (<vertex key> <fragment key>)`.

| Set | Count |
|---|---|
| Stage keys of the 394 left-out programs (`left_out.tsv`) | 365 |
| of which the 160 geometry programs use | 150 vertex, 10 fragment, **15 geometry** |
| Distinct stage keys in every `vk: in play` line of all 41 runs | 653 |
| **Overlap** with any left-out stage | **0** |

So no stage of a geometry program, and no stage of any other left-out program, was drawn in any run.

The geometry programs are large: 251-997 in `left_out.tsv`'s size column, median 705.

### 4. What these programs draw

**Unknown.** The task's step 1 (what the pass draws) needs a draw to dump, and there is none.
- All 160 are in `Shader/Sample.Nin_Ounce_NVN2.release.sarc.zs` (`M3-shaders.md` §4).
- That nothing from that archive's large programs has been drawn so far is verified (§3 above).
- Whether later content uses them is **unknown**.

## Decision

- **Skip** (task scope 3), with your agreement.
- **No skip-list entry** in `games/raiders/game.py`. The task allows one only if drawing without the geometry stage
  gives garbage. These programs are never drawn, so there is no such evidence.
- **The acceptance commands were not run.** They are for the implement outcome: the Deck run needs "the input
  script that reaches the effect", and no effect exists. The skip outcome's criteria are this report and your
  agreement.

## Not in this task: problem 7

`M4-first-frame.md` carries "T14: the gameplay hang (problem 7, program `cffdbb02c4dfbd39`; geometry-stage work or
its own task)". This is not geometry work (verified, `M4-first-frame.md` "Problem 7"):
- the program is `0:02ff83a48c3b8aee 1:6d6b06b5cd3001e9`, a vertex and a fragment stage only;
- neither stage is among the left-out programs.

So problem 7 needs **its own task**: the loop-bound inputs, then the SPIR-V loop exit, as that report's next steps
say. It was not worked on here.

## For later: how to re-trigger, and what is already known

**Re-trigger** when any run's log has a `vk: dropped stages:` line:
```bash
grep -n "dropped stages" work/runs/<name>/hookshot_log.txt
```
The line gives the program serial and each stage's NVN stage number. The likely place is play past the prologue
(other levels or modes) (**inferred**).

**Already known, for the implement outcome:**

| Fact | Status |
|---|---|
| The Deck's GPU supports geometry shaders: `AMD Custom GPU 0405 (RADV VANGOGH)`, Mesa `26.2.0-devel (git-5c65d4fc31)`, `geometryShader = true`, `maxGeometryOutputVertices = 256` (`vulkaninfo` on the Deck) | verified |
| Eden's Maxwell front end and SPIR-V back end have geometry code: `frontend/maxwell/translate_program.cpp`, `ir_opt/geometry_compaction_pass.cpp`, `backend/spirv/emit_spirv_special.cpp` and others (`grep -rln Geometry gpu/vk/eden/shader_recompiler`) | verified that the files exist; that they work for NVN2 programs is **unknown** |
| The Ampere lowering (`frontend/ampere/lower_to_maxwell.h`) has no geometry-specific handling. Its only stage-specific opcodes found are ISBERD/ISBEWR for task and mesh (`:3447`) | verified by grep; what geometry needs there is **unknown** |
| Only 15 distinct geometry stages, so an offline lowering pass over them is small | verified (§3) |
| Whether Eden (Switch 2 path), Lichii or Eglantine translate Ampere geometry stages | **unknown**: not researched, because the skip outcome does not need it. It is the first step if the task is reopened |
| The task's pitfalls still apply: the program cache keys by `codes[4]` (`vk_shader.cpp:2177`, slots 2-3 are 0 today), and tests read `vk_shader.cpp` by text | verified |

## Upstream PR candidate

None from this task: nothing was changed. Geometry-stage translation stays a generic candidate (T25) if it is ever done.
