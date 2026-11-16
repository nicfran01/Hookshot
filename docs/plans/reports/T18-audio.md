# T18 · Audio

**Result: done.** Gameplay was silent. Every bit of sound after the startup logo went nowhere, because the game believed its
released sub mixes were still acquired. That is fixed. The 29 `nn::audio` stubs the game called are implemented. On the
660 s gameplay run, 0 audio or codec stubs were called and the output logged 0 underruns. You listened at the Deck for the
whole run and heard music, effects and voices correct, at the right pitch, with no crackle.

Claims are **verified** (path, command or log line named), **inferred** or **unknown**. Logs are in `work/runs/audio0`,
`audio0b`, `audio0c` and `audio1` on the Mac and are not committed. So are the mixed WAV dumps (`mix.wav`).

## Runs

All runs are on the Deck: SDL3, stereo, `--window --user-from /home/deck/raiders/work/t17_user_seed`, the
`area1_loop.txt` route, and `HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720`.

| Run | Build | Length | What it showed |
|---|---|---|---|
| `audio0` | effects and stubs implemented | 180 s, `HOS_AUDIO_TRACE=1 HOS_AUDIO_STATS=1 HOS_AUDIO_DUMP` | 0 audio stubs called. The mix was **silent from about 35 s to the end**: 24 of 176 seconds had any signal, all before 40 s. |
| `audio0b` | + mix release trace | 75 s | The cause (below). |
| `audio0c` | + released mixes left empty | 180 s, as `audio0` | 18 sub mixes acquired (6 before the fix), 0 calls on an unknown sub mix (4,478 before). 6 of 177 seconds silent (loading). Loudest sample 13,420 of 32,767; 0 clipped. |
| `audio1` | + latency log (final) | 660 s, `HOS_AUDIO_TRACE=1 RX_VK_FRAME_LOG` | The acceptance run below, with you listening. |

## What was wrong

1. **No sound in gameplay** **(verified)**. After the startup logo the game released its six sub mixes
   (`audio: release mix 1..6`, `audio0b` lines 1698-1703). It then set volumes and destinations on the same six objects
   without acquiring them again. Every later call found no mix (`sub mix -1`), and every voice went to splitters whose
   destinations were unknown. The game's sub mix wrapper asks whether the mix is acquired before it calls `AcquireSubMix`
   (`0x83577228`, then `b 0x83f70780`) and before `ReleaseSubMix` (`0x8357728c`, then `b 0x83f707a0`). The runtime left its
   handle in the object after the release, so the game saw "acquired" and skipped the acquire.
   - **Fix:** `release_mix` zeroes the object's handle word. The console leaving the object empty is **inferred**: the
     virtual at `+0x70` could not be found statically. The run is the evidence: `audio0c` re-acquires and plays.
   - This is not a T18 regression: the same path is in upstream, and every earlier run was muted (`HOS_AUDIO=0`).
2. **Two wrong answers** **(verified by disassembly)**. `GetAudioDeviceOutputVolume` and
   `GetAudioRendererVoiceDropParameter` return a float that the game stores (`str s0` at `0x83559fd8` and `0x83571d9c`);
   the stub left s0 unset. `AcquireAudioOutputDeviceNotification` left its event uninitialised.
3. **Removed I3DL2 reverbs kept their slot** **(verified in code)**. `RemoveI3dl2Reverb` was a stub. A removed reverb never
   freed its slot, and the 17th `AddI3dl2Reverb` would be refused. The game adds one per graph build (3 in `audio1`).
4. **Delay, biquad filter effect, aux state and splitter destination filters were stubs.** All their setters answered 0
   and their getters returned nothing.

## Stubs called (step 2)

These counts come from every log under `work/runs` before T18. The runtime logs a stub once a run, so a count is a number
of runs, not of calls.

| Group | Imports | Runs | Class (as T09) | Now |
|---|---|---|---|---|
| Device: `GetAudioDeviceOutputVolume`, `AcquireAudioOutputDeviceNotification` | 2 | 109 | wrong answer | float back (set value, 1 default); event initialised |
| Device: `GetAudioRendererVoiceDropParameter` | 1 | 109 | wrong answer (s0 unset) | 1.0 (Eden's renderer default, **inferred**) |
| Device: `Is/SetDeviceOutputVolumeAutoTuneModeEnabled` | 2 | 109 | safe | kept, not applied |
| Aux: `SetAuxInputOutput`, `SetAuxEnabled`, `RemoveAux` | 3 | 109 | safe | state and removal |
| `RemoveI3dl2Reverb` | 1 | 109 | wrong answer (slot leak) | slot freed, buffer returned |
| `SetSplitterBiquadFilterParameter` (2 overloads) | 2 | 109 / 102 | safe | queued, applied per destination |
| Biquad filter effect: Add, SetInputOutput, SetEnabled, SetParameter, IsEnabled, Remove | 6 | 24 / 6 | wrong answer (getters) | DSP |
| Delay: Add, 5 float setters, Set/GetDelayTime, Set/IsDelayEnabled, SetInputOutput, Remove | 12 | 23 / 5 | wrong answer (getters) | DSP |
| `IsDelayRemovable` | 1 | 1 | (implemented before T18) | — |

**`nn::codec` (step 5)** **(verified)**. No `nn::codec` stub appears in any log under `work/runs`, `audio1` included. The
AAC and H.264 names stay uncalled.

Build: the stubbed OS-facing imports went from **273 to 224** (`standalone: 584 HLE functions in host/, 224 OS-facing
imports stubbed`).

## Effects and how each is handled (step 3)

| Effect | Game uses it | Handling | Source |
|---|---|---|---|
| I3DL2 reverb | yes: 1 per graph, on sub mix 5, 6 channels, inputs and outputs 0 1 (`audio1`: 3 adds) | DSP, upstream's (unchanged); now removable | `host/nn_audio.c` `reverb_frame` |
| Aux | yes: 2 per graph, sub mixes 5 and 6 | pass-through: the mix's buffers as they are; enabled state, channel map and removal kept | upstream decision kept |
| Delay | yes: in levels (`flick1` added one; the `area1_loop` route does not) | **DSP**, ported from Eden's `src/audio_core/renderer/command/effect/delay.cpp` (master, fetched 2026-11-15; the page shows no commit), in floats; disabled means the input as it is | header comment above `delay_frame` |
| Biquad filter effect | yes: in levels (`flick1`) | **DSP**: one TDF-II biquad on the given buffers. It runs only when the effect is enabled *and* the parameter's own flag is set (the game sets both: `0x835813d8`); otherwise the input passes as it is | as the voice biquad |
| Splitter destination biquads | the game zeroes both filters each time it sets a destination (`0x83597dfc`, `0x83597e1c`); 6 other call sites; 0 enabled in `audio1` | DSP, queued to the update like the splitter volumes, on a copy for that destination only | — |
| Light limiter | the limiter's setters only (implemented before T18); `AddLightLimiter` never called | unchanged | — |

- **Order** **(inferred)**: a mix runs its effects in the order they were added, before it is mixed on.
- **Delay wet gain** **(unknown)**: the game never sets it (`SetDelayWetGain` is not imported), so it is 1. The console's
  SDK default is unknown. Delays are not on the route you listened to, so no ear check covers it yet.
  `HOS_AUDIO_NO_DELAY=1` turns every delay off for an A/B.
- **Delay defaults** **(inferred)**: a new delay is disabled, at its maximum time, in gain 1, feedback 0, dry 1. The game
  sets all of these before enabling it (its wrapper at `0x83580a60`). `GetDelayTime` returns nanoseconds (the game compares
  it with ms × 1,000,000 at `0x83580aac`).
- **Decision:** no pass-through for delay or the biquad effect. Both are small, and Eden documents their behaviour.

## Device parameters, underruns, latency (step 4)

- **Device** **(verified, `audio1`)**: `sdl: audio device SDL3, 48000 Hz, 2 channels, S16, 480 sample frames a callback`
  (10 ms). The game mixes stereo (`audio: stereo for the game (the default output has 2 channels)`). PipeWire 1.6.8's
  default spec is float32 stereo at 48 kHz (`pactl info`).
- **Underruns:** new counters.
  - `host/posix/win32_posix.c` counts gaps: SDL asked for more than the queue held, after it had been playing.
  - `host/nn_audio.c` counts frames dropped because the device was behind.
  - The mixer logs `audio: output underrun: …` every 10 s, only when either count changed.
  - Before T18 neither was counted, so the task's grep could not fail.
- **`audio1`: 0 gaps, 0 dropped** for 660 s. `audio0` dropped 15 frames in its first 10 s, while the device started, and
  none after.
- **Frame-time spikes do not reach the sound** **(verified)**. `audio1`'s frame log has 13,322 frames over 650 s: median
  45.2 ms, p99 70.7 ms, max 439.2 ms, 10 frames over 100 ms. Underruns stayed at 0: the mixer thread keeps its own 5 ms
  clock. **Buffer left as it is** (10 blocks of 10 ms, SDL's 480 frames).
- **Latency** **(verified)**: `audio: output latency at 60 s: 5 of 10 blocks queued (50 ms), then the device's own buffer`.
  That is about 60 ms with SDL's 10 ms callback buffer, plus PipeWire's own quantum, which was not measured (**unknown**).

## Acceptance criteria (as run)

The run adds `--window --user-from …` and the handheld switches to the task's command, so you could watch and your real save was not touched (memory
note; T17 runs). `HOS_AUDIO_TRACE=1` and `RX_VK_FRAME_LOG` only add log lines and a frame log.

| Command | Result |
|---|---|
| `.venv/bin/python -I -B tests/run_all.py audio codec` | `10 passed, 0 failed, 0 skipped` (includes the new `tests/test_audio_effects.py`) |
| `scripts/deck/run.sh audio1 660 --sound --window --user-from /home/deck/raiders/work/t17_user_seed -- HOS_INPUT_SCRIPT="$(cat games/raiders/scripts/area1_loop.txt)" HOS_HANDHELD=1 HOS_WINDOW_SIZE=1280x720 HOS_AUDIO_TRACE=1 RX_VK_FRAME_LOG=frames.csv && scripts/deck/fetch.sh audio1` | `stopped at the time limit`, 44 screenshots, 82,299 log lines, no crash or fatal line |
| `grep -ciE "underrun\|xrun" work/runs/audio1/hookshot_log.txt` | `0` |
| `.venv/bin/python -I scripts/trace_report.py work/runs/audio1/hookshot_log.txt \| grep -c "audio.*wrong answer\|audio.*blocking"` | `0` |
| (stricter: the Class column is empty without `--md`, so the line above is 0 whatever is called) `… trace_report.py … \| grep -c "\| nn::audio \|\|\| nn::codec \|"` | `0`. The run called 6 generated stubs, none in `nn::audio` (`flick1` before T18: 37, 29 of them audio) |
| User check: about ten minutes in the first area | **You listened to all of `audio1`: music, effects and voices correct, right pitch and speed, no crackle; the mix sounded like the console.** |

Full Mac suite (`tests/run_all.py`): `300 passed, 9 failed, 42 skipped`. The 9 failures are the ones
`mac-test-baseline.md` lists (ASan hang, `/proc`, Linux headers, temp symlink), so this is no regression.

## Tests (step 6)

`tests/test_audio_effects.py` and `tests/audio_effects_test.c` cut the actual effect code out of `host/nn_audio.c` and run
it on authored buffers:

- **bypass:** a disabled delay, a biquad with its parameter off or the effect off, and an enabled aux leave a synthetic
  buffer bit for bit, over 4 frames.
- **delay echo:** an impulse returns every 48 samples (1 ms) at (feedback × 0.98)^(k-1); `GetDelayTime` is in ns and held
  to the maximum.
- **effect order:** add order decides the result.
- **reverb removal:** 16 adds, a remove, the next add is taken.
- **splitter biquad:** queued until the update, applied to its destination only, cleared by the game's all-zero reset.
- **mix release:** the object is left empty.
- **device:** the float answers and the event.

## Files

- `host/nn_audio.c` (upstream, each edit marked `(raiders)`): the effects above, released mixes left empty, the device
  answers, splitter biquads, drop count, underrun and latency log lines.
- `host/hos_sdl.c`: logs the device SDL opened.
- `host/posix/win32_posix.c`: underrun counters.
- New: `tests/test_audio_effects.py`, `tests/audio_effects_test.c`.
- The task named `host/posix/display_sdl.c` for the SDL device. The device is opened in `host/hos_sdl.c`, behind the
  waveOut shim in `win32_posix.c`.
- **Upstream candidates (T25):** the released-mix fix, the delay and biquad effects, and the I3DL2 removal are generic.

## Remaining differences from the console by ear

- **Delay and the biquad effect have not been heard.** They are used in levels, not on `area1_loop`; the delay's wet gain
  is a guess (1). A listening run in a level, with and without `HOS_AUDIO_NO_DELAY=1`, would settle it.
- **No side-by-side with a console was done.** You judged the reverb mix by memory. The I3DL2 DSP is upstream's approximation
  (`HOS_AUDIO_NO_REVERB=1` for an A/B).
- **Aux effects pass through** instead of handing the game its send buffer. If the game uses aux for something it would
  play back (**unknown**), that sound is missing. Nothing missing was heard on the route.
