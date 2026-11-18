# Gyro settings follow the TV set on the Deck (2026-11-17)

**Short answer.**
- **Cause:** Raiders has two sets of controller settings in its save: `ControlOptionHandheld` and
  `ControlOptionOther` (TV, tabletop, Pro Controller). It picks the set from the **Npad style of the controller**,
  not from the console's operation mode. The runtime always reported FullKey (a Pro Controller) on No.1 (T15's
  decision), so even in the handheld profile the game used `ControlOptionOther`. That set holds the TV-mode gyro
  switch (**verified**, §2).
- **Fix:** in Raiders' handheld profile (`HOS_HANDHELD=1` or the Insert menu's Profile), `GetNpadStyleSet` now
  answers **Handheld** on No.1 instead of FullKey. Docked, and for the other games, No.1 stays FullKey. Nothing else
  changes: same npad id, same state reader, same six-axis and vibration handles.
- **Status:**
  - The cause is verified in the game's code, and at run time on the Deck in both profiles (§4).
  - The game-free test passes.
  - Still to do: **your check in Gaming Mode** that the handheld gyro switch now takes effect.

Claims are tagged **verified** (with the command, address or log line), **inferred** or **unknown**. Addresses are
guest addresses in the main module of build `abb30e2f…`, read with capstone from `work/image/image.bin` and the lifted
C in `work/sa/gen/` (both are game data and stay in `work/`).

## 1. What the game reads (verified)

- **Npad style:** T15's `inp_a` log has `GetNpadStyleSet` for every id (0-7 and `0x20`, lr `0x831cfa48`) and
  `GetNpadStates(FullKey)` on npad 0 only. The runtime answered FullKey on No.1 in both profiles
  (`host/nn_hid.c`, `GetNpadStyleSet`).
- **Operation mode:** `nn::oe::GetOperationMode` answers 0 (Handheld) when `HOS_HANDHELD=1` (`host/nn_applet.c`).
  The game calls it from three places: `0x83cba5e0`, `0x83e0e78c` (a constructor that stores it at +0x300) and
  `0x83eafeb0`, the notification loop for message `0x1e` (OperationModeChanged). That last one stores
  `mode != 1` at +0x546 of a global object. None of the three reaches the settings choice below.

## 2. What picks the settings set (verified, static)

1. **The pad poller**, `0x831cf9c0` (vtable `0x84bf5dd0`), is the only caller of `GetNpadStyleSet` (PLT
   `0x83f6f960`, from `0x831cfa44`). It loops over 9 slots (slot 8 is npad `0x20`). For each slot it turns the style
   bits into a type, which it stores at manager+0x30+4·slot, and reads that slot's state with the matching
   `GetNpadStates`:

   | Style bit tested (in this order) | Type | State read |
   |---|---|---|
   | 2 JoyDual (also 12) | 2 | `GetNpadStates(JoyDual)` |
   | 0 FullKey | 0 | `GetNpadStates(FullKey)` |
   | 3 JoyLeft (also 13) | 3 | `GetNpadStates(JoyLeft)` |
   | 4 JoyRight (also 14) | 4 | `GetNpadStates(JoyRight)` |
   | 1 Handheld | 1 | `GetNpadStates(Handheld)` |
   | none | `0xf` | — |

   FullKey is tested before Handheld, so a style set holding both counts as FullKey. The fix answers Handheld alone.
   The FullKey and Handheld branches differ only in the type and the state reader: both clear the same three flags
   (`w23`, `w26`, `w28`), so the six-axis, vibration and Jcms set-up after them runs the same way.
2. **The player controller**, `0x83dc5100`, copies its slot's type from that table (`ldr w25, [x0+0x30+4·slot]`) to its
   own +0x17d (`strb w25, [x19, #0x17d]` at `0x83dc533c`).
3. **The settings choice**, `0x825a3440`, reads that byte (`ldrb w21, [x8, #0x17d]`) and passes the save's
   `ControlOptionHandheld` (+0x1b00) when it is 1 (Handheld), else `ControlOptionOther` (+0x1b80):
   `cmp w21, #1; mov w10, #0x1b80; mov w11, #0x1b00; csel x10, x11, x10, eq` at `0x825a34a4`-`0x825a34b8`.
4. **The save's field names** (from the serializer `0x829256a0`): `ControlOptionHandheld` is at +0x1b00 and
   `ControlOptionOther` at +0x1b80.
5. **What a set holds** (from the `spl::ControlOption` vtable near `0x84b66688`): `CameraSpeedStickDigital`,
   `CameraSpeedGyroDigital`, `IsEnableGyro`, `IsReverseUD`, `IsReverseLR`.

**So:** the handheld set applies only to a controller with Handheld style, which is the Joy-Cons attached to the
console. A Pro Controller on an undocked console gets the TV set. That fits what you saw: with FullKey reported, only
the TV-mode gyro switch had an effect. It also means the stick speed and both inversions were coming from the TV set.
(**Inferred:** the two save fields are of type `spl::ControlOption`. Their names say so, and the observed behaviour
fits.)

## 3. The change

- **`host/nn_hid.c`:** a new `npad_style()` gives `STYLE_HANDHELD` (bit 1) when `hos_game_is("raiders")` and the
  handheld profile is on, else `STYLE_FULLKEY`. It logs once: `hid: npad No.1 is Handheld (the handheld profile)
  style` or `hid: npad No.1 is FullKey style`. `GetNpadStyleSet` answers it on No.1 and 0 elsewhere, as before.
  Comments are marked `(raiders)`.
- **`host/nn_applet.c`:** a new `hos_handheld_profile()` exposes the existing `handheld()`. It is one line, marked
  `(raiders)`.
- **Left unchanged:**
  - `npad_states`, which `tests/test_input_background.py` cuts out by text. `GetNpadStates(Handheld)` already used
    it.
  - `ShowControllerSupport` (No.1) and the six-axis handles.
  - The vibration handle's style byte, which stays 3 (FullKey). `vibration_send` reads only the device index.
    **Unknown:** whether the game checks that byte against the style. The Deck check watches for vibration lines.
- **Why No.1 and not npad `0x20`:** a real console puts Handheld style on npad `0x20`. But the poller accepts
  Handheld on any slot, and T15 showed the game reads whichever id has a style. Keeping the pad on No.1 keeps every
  T15 path (`npad_states`' `connected = id == NPAD_NO1`, its tests, controller support) as it is. Moving it to
  `0x20` is the more faithful option if some other part of the game turns out to need it.
- **Why gated on Raiders:** Ocarina's motion path depends on its FullKey answers (`GetSixAxisSensorHandles`' comment),
  and a Handheld style there is untested. A generic version (the handheld profile means Handheld style for every
  game) is a candidate upstream PR once it has been tried with Ocarina.

**Test:** `tests/test_hid_npad_setup.py` now also compiles `npad_style` with a fake `hos_game_is` and a fake
`hos_handheld_profile`. It checks:
- docked: FullKey (1) on No.1 and 0 on `0x20`, as before;
- Raiders handheld: Handheld (2) alone on No.1, and 0 on every id from 1 to `0x20`;
- Ocarina handheld: FullKey;
- the style line is logged once.

## 4. Deck check (verified)

**Build:** `task/T21-shader-and-pipeline-caches` at `9e888dd` with this branch's commit cherry-picked on top,
uncommitted, in a detached worktree. That way the Deck kept T21's work.
- `scripts/deck/build.sh` gave `compiled in 14s, 0 failed` and `build (lift): 200 s`, exit 0.
- `~/raiders/src` and `~/raiders/work/sa/build/hookshot` are now that combined tree. The Gaming Mode shortcut runs
  this build.

**Runs:** both use T15's script (`games/raiders/scripts/new_game.txt`, `HOS_INPUT_FRAME_CLOCK=1`), last 240 s, take
a shot every 150 presents, and run with `--user-from /home/deck/raiders/work/t17_user_seed`.
- The real save is unchanged: md5 `5ea39bb3…` before and after.
- Logs and shots are in `work/runs/gyro_{hh,dk}/` (not committed).

| | `gyro_hh` (`HOS_HANDHELD=1`) | `gyro_dk` (docked) |
|---|---|---|
| Style line | `hid: npad No.1 is Handheld (the handheld profile) style` | `hid: npad No.1 is FullKey style` |
| State the game reads | `GetNpadStates(Handheld), npad 0 (lr 0x831cfb20)`: the poller's Handheld branch (`0x831cfb1c`) | `GetNpadStates(FullKey), npad 0 (lr 0x831cfab4)`, as in T15 |
| Six-axis | `six-axis handles: 2 asked for, 3 reported` | the same |
| Vibration lines | the same set as docked (counts only, strongest 0.00) | — |
| Shots | 57. The hub at 4500. At 8550 the camera is behind the nets, so the walk and the turn reached the game (as in T15's `input1h`) | 36. The hub with its HUD, but the 3D is drawn wrong: the docked rendering fault T15 §2 recorded, on a path this change does not touch |
| Device loss, validation errors, "dropped stages", "read no controller" | none | none |

**Not checked here:**
- The gyro itself. These runs are headless and nobody tilts the Deck.
- Which settings set is in effect at run time. The choice is in game code (§2) and is not logged.

## Acceptance

| Done means | Result |
|---|---|
| The cause is verified | **Met.** Static: §2's chain from the style bits to `ControlOptionHandheld`. Run time: the handheld run reads the Handheld state on No.1 (§4) |
| A fix with a game-free test | **Met.** `.venv/bin/python -I -B tests/test_hid_npad_setup.py --cc cc` passes. The full `tests/run_all.py` gives `301 passed, 10 failed, 42 skipped`. 9 of the failures are the baseline's known Mac failures (`mac-test-baseline.md`). The 10th, `test_lifter_harness_posix.py`, fails because this branch's fresh worktree has no built `liba64emit.so` (`dlopen … no such file`), a build file that exists only in the main checkout |
| A Deck check of both profiles | **Met** for what a headless run shows (§4). The settings effect needs your Gaming Mode check below |

**Branch:** `task/gyro-settings-mode`, from `main` at `632e782`. Committed, not pushed. It merges cleanly with T21:
neither branch touches the other's files.

## Follow-ups

- **Your check in Gaming Mode:** with the new build, turn the **handheld** gyro switch off and confirm that it now
  takes effect, and that the TV one no longer does.
  - In this profile, the handheld set's stick speed and inversion now apply too. If you had tuned them in the TV set,
    set them again in the handheld one.
  - With plan B (Steam Input's gyro on the right stick, T15 §5), the game's gyro switch has no effect at all. Check
    with a launch where the game sees the gyro itself.
- **Button guides:** the game reads the controller type (+0x17d) in about 40 other places (a scan for `ldrb …,
  #0x17d]`; not all of them are this object). What they show for Handheld, such as icons or Joy-Con guides, is
  **unknown**. It is what a real console shows when undocked.
