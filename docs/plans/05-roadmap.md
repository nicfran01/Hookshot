# 05 · Roadmap

Each milestone has one testable exit criterion. Tasks are sized for one Opus session each; a session that
finds more than it can finish writes a blocker report (`06-handoff-guide.md`) instead of stretching.
At a few hours a week, expect one or two tasks a week: 27 tasks is roughly four to six months, with wide
error bars on M4, M5 and M7 **[inferred]**.

The original suggested M0 (reproduce a Hookshot build of its own game) is replaced by a toolchain-only M0,
because the user does not have that game.

## Order and dependencies

```mermaid
flowchart LR
    T01[T01 fork] --> T02[T02 Mac checks]
    T01 --> T03[T03 Deck env]
    T02 --> T04[T04 game config]
    T04 --> T05[T05 ingest fixes]
    T04 --> T06[T06 lift gating]
    T04 --> T07[T07 host gating]
    T03 --> T08[T08 first build + boot]
    T05 --> T08
    T06 --> T08
    T07 --> T08
    T03 --> T08a[T08a lifter tests on Linux]
    T06 --> T08a
    T08a --> T13
    T08 --> T09[T09 trace report]
    T08 --> T12[T12 shader census on Deck]
    T09 --> T09a[T09a built-in font stand-in]
    T09a --> T10[T10 offline guard, then answers as traced]
    T09a --> T11[T11 device limits, then NVN2 procs as traced]
    T09a --> T13[T13 first frame]
    T10 --> T13
    T11 --> T13
    T13 -.->|a trace shows their calls| T10
    T13 -.->|a trace shows a missing proc| T11
    T12 --> T13
    T13 --> T14[T14 geometry stage, conditional]
    T13 --> T15[T15 input + gyro]
    T13 --> T16[T16 saves]
    T15 --> T17[T17 gameplay correctness]
    T16 --> T17
    T17 --> T17a[T17a UI and overlay rendering]
    T17a --> T17b[T17b missing ground]
    T17b --> T17c[T17c world flicker with the copies]
    T17 --> T18[T18 audio]
    T17 --> T19[T19 movies]
    T17 --> T20[T20 memory]
    T17 --> T21[T21 shader caches]
    T17 --> T22[T22 CPU performance]
    T20 --> T23[T23 stability soak]
    T17a --> T23
    T17b --> T23
    T17c --> T23
    T21 --> T23
    T22 --> T22a[T22a game speed and cap]
    T22 --> T23
    T22a --> T22b[T22b fixed-step loop and cap]
    T22b --> T22c[T22c hold 60 fps]
    T22c -.->|after step 1| T22d[T22d sync with Longshot]
    T22d -->|steps 2-7| T22c
    T22c --> T23
    T23 --> T24[T24 packaging]
    T24 --> T25[T25 upstream PRs]
    T25 --> T26[T26 storage cleanup, last]
```

De-risking is front-loaded: T12 (do the shaders translate on RADV at all?) and T09 (what does the game call
that the runtime lacks?) run as soon as a binary exists, before any effort goes into the picture. Frame rate
and memory are first measured in T13 and T17, not left to M7.

**The trace is a loop, not one pass.** The first trace stopped at the first blocking call (the built-in
font), long before any submit, so it could not list what comes after. From T09a on, each task that gets the
boot further regenerates `reports/M3-trace.md` from its own run. T10's answers (Part B) and T11's procs are
done when a trace shows their calls, which may be as late as T13 or T15; the dotted arrows above are those
returns. Owners by namespace: the "Ownership of traced calls" table in `tasks/T10-offline-stubs.md`.

## Milestones

### M0 · Toolchain proven without a game
- **Tasks:** T01, T02, T03.
- **Exit:** on the Mac, `python -I -B tests/run_all.py` finishes with every failure explained in
  `docs/plans/reports/mac-test-baseline.md`. On the Deck, `scripts/deck/setup.sh` ends by building
  `hookshot_vk.so` with `RX_VK_ONLY=1` and prints a RADV driver line that includes `VK_EXT_mesh_shader`.
- **Risk retired:** the build host. If the Deck cannot build the renderer, stop and choose another host
  before touching game code.

### M1 · Ingest and version-check the Raiders dump
- **Tasks:** T04, T05.
- **Exit:** `python -I nx2/make_game.py --check --exefs <dump>/exefs` prints
  `@@check ok …` for build `abb30e2f`, and `@@check bad …` for a folder whose `main` differs;
  `python -I nx2/shader_census.py <romfs> --out work/raiders_shaders.bin` reports 22,042 programs.

### M2 · Lift, link, reach `nnMain`
- **Tasks:** T06, T07, T08, T08a (T08a is not part of the exit; it must be done before T13).
- **Exit:** on the Deck, `work/sa/build/hookshot` exists and a `HOS_TRACE=1` run logs the boot sequence
  through `nnMain` and reaches `nvnBootstrapLoader` (Hookshot's stage S2, `docs/design.md` §6), or stops at a
  named unimplemented call recorded in `docs/plans/reports/M2-boot.md`.

### M3 · Trace everything up to the first crash or hang
- **Tasks:** T09, T09a, T10 (Part A; Part B if triggered), T11 (device limits; procs if triggered), T12.
- **Exit:** the boot passes the built-in font call (T09a); the offline guard is in place and a run shows no
  non-loopback socket (T10 Part A); `docs/plans/reports/M3-trace.md`, regenerated from the latest run, lists
  every stub and NVN proc the game called with a class and an owner; `docs/plans/reports/M3-shaders.md` gives
  the translate/lower pass rate for all stages on RADV.
- **Moved to M4:** "no blocking entry remains before the first `nvnQueuePresentTexture`". The first trace
  showed that blocking calls are found one at a time as the boot advances, so clearing them all is part of
  T13's loop, with T10 Part B and T11 run when their calls appear.
- **Risk retired:** 5 (shader gaps). Risks 6 (unknown calls) and 7 (online dependency at boot) are only
  retired at the M4 exit.

### M4 · First frame and title screen  — **Gate 1**
- **Tasks:** T13 (with T10 Part B and T11 as their calls appear), then T14 only if T13's log shows "dropped
  stages" on something visible.
- **Exit:** `scripts/deck/run.sh title 180` leaves a screenshot in `work/runs/title/shots/` that shows the
  title screen, and the log has no "device lost". The user confirms the picture against the console.
- **Gate:** if this needs more than about six sessions beyond T13's first, write a re-plan before continuing.
  Sessions spent in T10 Part B and T11 count towards the six. Each `HLE()` added costs a relift of about 45
  minutes on the Deck (T08: 2,544 s), which is the main cost of this loop.

### M5 · In game and controllable  — **Gate 2 (first measurement)**
- **Tasks:** T15, T16, T17.
- **Exit:** from the Deck's own controls the user starts a new game, reaches the first playable area, moves,
  aims with gyro or the documented fallback, saves, quits and continues from the save. T17's report records
  average fps and RSS in that area and confirms ink behaviour (swimming in own ink, slowed in enemy ink).

### M6 · Audio, movies and rendering
- **Tasks:** T18, T19, T17a (added after T17: no other task covered rendering correctness), T17b (added after T17a's
  user check: draws left out after the gear menu), T17c (added after T17b: world flicker with T17a's copies).
- **Exit:** music and effects play without crackle for ten minutes in the first area; one of the
  `UI/Movie/Gadget_*.webm` clips plays in its menu at normal speed; the HUD shows no flicker in normal play and the
  scene keeps its brightness after the gear menu (T17a's criteria); the ground stays visible after the gear menu (T17b's
  criteria); no world, model or character flicker with the stick or the gyro, in the hub or a level (T17c's criteria).

### M7 · Deck stability and performance  — **Gate 2 (verdict)**
- **Tasks:** T20, T21, T22, T22a (added after T22's blocker: Raiders' real-time step and the cap), T22b (added after T22a's blocker: the
  fixed-step loop and a true cap; it ended at a stop point), T22c (added after T22b's blocker: hold 60 fps, power and the
  Gate 2 verdict), T22d (added after T22c's blocker: the upstream sync with Longshot, between T22c's step 1 and its
  steps 2-7), T23.
- **Exit:** a one-hour session in Gaming Mode with no crash, no `gfx_` timeout in `journalctl -k`, RSS + GPU
  memory ≤ 12.5 GB, the frame-rate clause below, and no new pipeline compiles on a second visit to an area.
- **Frame-rate clause** (revised 2026-11-23): Raiders steps a fixed 1/60 s a frame, so its speed is fps ÷ 60 and a cap
  below 60 slows it (T22a, T22b). The clause is read as **60 uncapped where held, else fps ÷ 60 speed**:
  - **held:** uncapped, T22c's **held-60 check** passed on the T17 route in each of three runs. From 90 s: every
    complete 10 s window of `RX_VK_FRAME_LOG` has 590 frames or more (59.0 fps); every `HOS_RAIDERS_TIME_LOG` window
    from the 20th is at 0.98 of wall time or more (the game within 2% of its own speed); p99 of frame times is under
    25 ms. p95 is reported, not judged: a held 60 already measures 20.5-21.0 ms, because presents land on the 60 Hz grid
    with about ±2 ms of jitter (revised again 2026-11-23, `reports/BLOCKER-T22c-2026-11-23.md`);
  - **not held:** the report states the fps and the speed it gives (fps ÷ 60, measured with `HOS_RAIDERS_TIME_LOG`), in
    the hub and a level. A cap below 60 (`HOS_FPS_CAP`) is a switch for the user, never a default, and is not counted as
    holding the clause.
- **Gate:** 60 not held after T22c → record the fps, the speed and what was tried, and decide with the user: accept fps
  ÷ 60 speed as playable, continue (T22b's parked option A, or upstream performance work landing meanwhile), or stop.

### M8 · Packaging and a Gaming Mode launch
- **Tasks:** T24, T25.
- **Exit:** on a Deck with no build container, the fork's AppImage builds the game from the dump with one
  command and the non-Steam shortcut starts it from Gaming Mode with saves in
  `~/.local/share/raiders-recomp`. Generic fixes are open as PRs upstream, or listed with the reason they
  are not.

### M9 · Wrap-up: storage cleanup
- **Tasks:** T26 (after every other task, including any added later).
- **Exit:** the Deck holds only what runs the game (the game folder, the AppImage, saves, the shortcut and its caches,
  and the dump copy unless the user deletes it), with no build container; the Mac's `work/` is empty or holds only
  what the user chose to keep; the game still starts from Gaming Mode and continues the save.

## Standing activities

- **Upstream merge** at the start of every milestone (`03-architecture.md` §6). Upstream is Longshot
  (`longshot/main`) from T22d on; GitHub's Hookshot is gone.
- **Reports** live in `docs/plans/reports/` (names, counts, timings, decisions; never game data, never
  screenshots).
- **Plan revisions:** when a blocker report changes the plan, the planner (this role) edits the affected task
  files and notes the change at the bottom of this file.

## Open questions for the user

1. **GitHub fork:** created under which account, and public or private? (Needed by T01. A fork of a public
   GPL repo is normally public; that is fine because it never contains game data.)
2. **Deck details:** LCD or OLED, free space on internal storage and SD card, and are you willing to enable
   SSH on it? (T03.)
3. **Performance data in git:** hot-function lists, link order and PGO profiles hold addresses and counters,
   not code. Keep them local (default, strictest reading of the constraint) or commit them so a fresh clone
   builds fast?
4. **Renaming:** is it acceptable that binaries and switches keep upstream's names (`hookshot`, `HOS_`,
   `RX_`) internally, with only the window title, data folder and AppImage named for this project? (2026-11-23:
   upstream itself renamed `hookshot` to `longshot`; T22d follows it, keeping the rule "upstream's internal names".)
5. **Console comparison:** can you provide console screenshots or footage of the title screen and first area
   for the accuracy checks in T13 and T17? (They stay on your machines.)
6. **Before T22d:** merge `task/T22c-raiders-sixty-fps` (T22, T22a, T22b, T22c so far) into `main`? At planning time it
   is a fast-forward. T22d branches from `main` and merges Longshot there.
7. **Longshot account (T25):** Longshot takes pull requests only from a branch on a fork on its own Forgejo
   (`git.magicbean.dev`), so sending fixes needs an account and a fork there. Will you make them?

## Change log

- 2026-11-10: first version.
- 2026-11-10 (after T01): `windows-builder.yml` is guarded to upstream's repository instead of renamed, because
  `tests/test_recomplauncher_json.py` reads it (`reports/BLOCKER-T01-2026-11-10.md`; T01 and `03-architecture.md`
  §7 edited).
- 2026-11-10 (after T02): new task **T08a**. `nx2/test_insn.py` and `nx2/test_leaf.py` have Windows-only harnesses
  (`windows.h`, `VirtualAlloc`, SEH) and cannot run on the arm64 Mac, so T06 no longer runs them and T08 no longer
  defers to the Deck. T08a adds a Linux path (no edit to `third_party/`) and runs them on the Deck before T13.
  Also T25 candidate 9 and `02-gap-analysis.md` §2 (`reports/mac-test-baseline.md`).
- 2026-11-10 (after T09, `reports/BLOCKER-T10-2026-11-10.md`): new task **T09a** (built-in font stand-in). Every run
  stops at `nn::pl::GetBuiltInFontData`, which no task owned, and the trace saw no call in T10's namespaces. T10 is
  split: Part A (offline guard: source check, Discord presence off, run-time socket check) is unconditional and moved
  ahead of the answers; Part B (the offline answers) runs only when a trace shows its calls, and its acceptance
  requires a trace that ends past the font call. T11 likewise does its device-limits check now and its procs when
  traced. T13 depends on T09a and owns the stop-by-stop loop; an ownership table for traced calls is in T10.
  M3's "no blocking entry before the first present" moved to M4. T09 must be merged into `main` before T09a.
  Also `02-gap-analysis.md` §3 (`nn::pl` row) and `tasks/README.md`.
- 2026-11-13 (after T17a): new task **T17b**. T17a fixed the UI flicker and the overlays. Its user check (`check3`) found
  the ground missing after the gear menu, with world flicker from then on: 36-107 indexed draws a frame left out because
  their index buffer is in no imported pool (`reports/T17a-ui-rendering.md`, step 6). T17b owns it, before T23. M6 lists
  it, and its exit gains T17b's criteria.
- 2026-11-13 (after T17b): new task **T17c**. T17b fixed the missing ground (the renderer read only the host's first 8192
  memory pools). A world flicker remains while the camera moves, worst in a level. T17b's A/B ties it in part to T17a's
  copies as submitted (`reports/T17b-missing-ground.md`, What is left, item 1). T17c owns it, before T23. M6 lists it, and
  its exit's world-flicker clause moves from T17b's criteria to T17c's.
- 2026-11-17 (T22 blocker): new task **T22a**. A cap below 60 slows Raiders, whose game time follows frames;
  Hookshot's real-time step is Ocarina's (`reports/BLOCKER-T22-2026-11-17.md`). T22 keeps steps 1-5 (profile,
  threads, hot list, PGO); T22a owns the real-time step, the cap, power and the Gate 2 verdict.
- 2026-11-20 (T22a blocker): new task **T22b**. Raiders steps a fixed 1/60 s a frame and no factor drives the
  player's movement, so only a fixed-step loop can keep real time below 60 (`reports/BLOCKER-T22a-2026-11-20.md`,
  option A). T22a ends at its research (steps 1-3); T22b owns the loop, `HOS_FPS_CAP`, the cap, power and the Gate 2
  verdict, as a time-boxed spike with stop points.
- 2026-11-23 (T22b blocker): new task **T22c** (hold 60 fps), and M7's frame-rate clause revised. The fixed-step loop
  keeps game time but breaks the picture: the update stage records GPU commands, and two updates before a draw drop the
  game's uniform-buffer updates from about 1,334 to 53 a frame (`reports/BLOCKER-T22b-2026-11-23.md`). By the user's
  choice ("B now, then C"), T22b ends at step 2 with option B committed (`22f152b`: `HOS_FPS_CAP`, `HOS_RAIDERS_TIME_LOG`);
  the loop is parked outside git as option A. T22c is option C: cut the replay's CPU cost to p95 under 16.7 ms on the T17
  route, from T22's leads (the driver, `collect_in`, descriptors, the level problem, `RX_VK_ASYNC=1`'s hang), and takes
  T22b's steps 6-8 (gamescope, power, Gate 2). The clause "held at the chosen cap (target 30 fps or better)" no longer
  fits: a 30 cap halves Raiders' speed, and uncapped it is already met at 30 (0.3% of frames over 33.4 ms) while the game
  runs at 0.75-0.9 speed. It is now "60 uncapped where held, else fps ÷ 60 speed", and the gate asks the user to decide
  if 60 is not held. T23 now follows T22c, and its frame-rate reference is T22c's. Also `00-overview.md` (Gate 2),
  `tasks/T22b-raiders-fixed-step.md` (change log), `tasks/T23-stability-soak.md` and `tasks/README.md`.
- 2026-11-23 (T22c blocker, `reports/BLOCKER-T22c-2026-11-23.md`): **M7's frame-rate clause revised again**, and new
  task **T22d** (upstream sync with Longshot). T22c's step 1 found that a scene held at 60 (the gear menu: 59.9 fps,
  speed 0.999, work under 12 ms) already has p95 20.5-21.0 ms: presents land on the 60 Hz grid with about ±2 ms of
  jitter, not from the host's pacing or the swapchain. So "p95 under 16.7 ms" cannot be met even when 60 holds. "Held"
  is now T22c's held-60 check (every 10 s window at 59.0 fps or more, every time-log window at 0.98 of wall time or
  more, p99 under 25 ms), the report's option 1 with its bars of 59.5 fps and 0.99 loosened after the planning session
  ran them on session 1's runs: a held-60 floor run (`c60-win-fifo`) has a 594-frame window and the floor's slowest
  time-log window is 0.992; the baseline fails at 513-523 frames and 0.848-0.859. A display-time frame log (option 2)
  is an open item in T22c; pacing presents to their slots (option 3) is not taken. GitHub's `NotRexed/Hookshot` is
  gone; its continuation Longshot is 1,251 commits ahead with fixes for T22c's leads and a rewritten replay (97 conflict
  hunks in 40 files, a full rename). T22d merges it between T22c's step 1 and its steps 2-7, so the leads are not
  written twice; it has a stop rule falling back to cherry-picks on `78e1112`. Lead 1 (`collect_in`, Longshot's
  `316f9319`) was measured early: collection 42% cheaper, no frame gain, reverted; it returns with the sync. T22c's step
  order, keep rule (a lead's own cost, the frame not worse, interleaved A/B) and leads (the render thread replaces
  `RX_VK_ASYNC=1`) follow. Also `00-overview.md` (Gate 2, risk 8), `03-architecture.md` §1, §6, §7,
  `06-handoff-guide.md` §3, `reports/upstream-sync.md` (plan text), `tasks/T23-stability-soak.md`,
  `tasks/T25-upstream-prs.md` (Longshot as the target) and `tasks/README.md`; open questions 6 and 7 added.
- 2026-11-24 (user request): new task **T26** (storage cleanup), the last task, in a new milestone **M9**. Development
  used about 137 G on the Deck (95 G of it fetched runs in `~/raiders/work/runs`) and 95 G on the Mac (`work/`, the Mac
  at 94% full). T26 inventories it, proves the kept set runs the game from Gaming Mode, and removes the rest after the
  user approves; the dump copies stay the user's to delete. Also `tasks/README.md` and `00-overview.md`.
