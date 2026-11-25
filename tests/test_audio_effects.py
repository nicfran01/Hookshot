"""(raiders, T18) Compile the actual effect code of host/nn_audio.c around authored mix buffers: delay, the biquad filter
effect, the I3DL2 reverb's removal, the order a mix runs its effects in (Longshot's order counter, effect_order), a
released mix's object, the device answers the game reads back as floats, and the effects' "removable" answers. (Aux and
the splitter destinations' biquads are Longshot's since T22d: tests/audio_aux_test.c, tests/audio_biquad_test.c.)

A disabled or bypassed effect leaves a synthetic buffer exactly as it was; a delay puts an impulse back after its delay
time; removing an effect frees its slot. No game, SDK, output device or thread is used.

python -I -B tests/test_audio_effects.py [--cc gcc]
"""
import argparse
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

RUN_ALL_ARGS = ["--cc", "gcc"]

ROOT = Path(__file__).resolve().parents[1]

# The effect HLEs and their helpers, cut out by their first line (tests/test_audio_deadline.py's block()).
BLOCKS = (
    "static void apply(", "static void submit(", "static void commit(",
    "static void put_handle(", "static int get_handle(", "static float farg(", "static int mix_index(",
    "static Mix *mix_of(", "static void release_mix(",
    "static Reverb *reverb_of(", "static void add_reverb(", "static void remove_reverb(",
    "static Delay *delay_of(", "static void add_delay(", "static void remove_delay(", "static void delay_set(",
    "static Biquad *biquad_of(", "static void add_biquad(", "static void remove_biquad(",
    "static void ret_float(Ctx *c, float f) {",
)
HLES = (
    "_ZN2nn5audio8AddDelayEPNS0_19AudioRendererConfigEPNS0_9DelayTypeEPvmPNS0_10SubMixTypeENS_8TimeSpanEi",
    "_ZN2nn5audio11RemoveDelayEPNS0_19AudioRendererConfigEPNS0_9DelayTypeEPNS0_10SubMixTypeE",
    "_ZN2nn5audio14SetDelayInGainEPNS0_9DelayTypeEf",
    "_ZN2nn5audio20SetDelayFeedbackGainEPNS0_9DelayTypeEf",
    "_ZN2nn5audio15SetDelayDryGainEPNS0_9DelayTypeEf",
    "_ZN2nn5audio15SetDelayEnabledEPNS0_9DelayTypeEb",
    "_ZN2nn5audio14IsDelayEnabledEPKNS0_9DelayTypeE",
    "_ZN2nn5audio12SetDelayTimeEPNS0_9DelayTypeENS_8TimeSpanE",
    "_ZN2nn5audio12GetDelayTimeEPKNS0_9DelayTypeE",
    "_ZN2nn5audio19SetDelayInputOutputEPNS0_9DelayTypeEPKaS4_i",
    "_ZN2nn5audio15AddBiquadFilterEPNS0_19AudioRendererConfigEPNS0_16BiquadFilterTypeEPNS0_10SubMixTypeE",
    "_ZN2nn5audio18RemoveBiquadFilterEPNS0_19AudioRendererConfigEPNS0_16BiquadFilterTypeEPNS0_10SubMixTypeE",
    "_ZN2nn5audio26SetBiquadFilterInputOutputEPNS0_16BiquadFilterTypeEPKaS4_i",
    "_ZN2nn5audio22SetBiquadFilterEnabledEPNS0_16BiquadFilterTypeEb",
    "_ZN2nn5audio21IsBiquadFilterEnabledEPKNS0_16BiquadFilterTypeE",
    "_ZN2nn5audio24SetBiquadFilterParameterEPNS0_16BiquadFilterTypeERKNS0_22TBiquadFilterParameterIfEE",
    "_ZN2nn5audio14AddI3dl2ReverbEPNS0_19AudioRendererConfigEPNS0_15I3dl2ReverbTypeEPvmPNS0_10SubMixTypeEi",
    "_ZN2nn5audio17RemoveI3dl2ReverbEPNS0_19AudioRendererConfigEPNS0_15I3dl2ReverbTypeEPNS0_10SubMixTypeE",
    "_ZN2nn5audio26SetAudioDeviceOutputVolumeEPKNS0_15AudioDeviceNameEf",
    "_ZN2nn5audio26GetAudioDeviceOutputVolumeEPKNS0_15AudioDeviceNameE",
    "_ZN2nn5audio34GetAudioRendererVoiceDropParameterENS0_19AudioRendererHandleE",
    "_ZN2nn5audio36AcquireAudioOutputDeviceNotificationEPNS_2os11SystemEventE",
    "_ZN2nn5audio16IsDelayRemovableEPKNS0_9DelayTypeE",
    "_ZN2nn5audio21IsCompressorRemovableEPKNS0_14CompressorTypeE",
    "_ZN2nn5audio18IsCaptureRemovableEPKNS0_11CaptureTypeE",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cc", default="cc")
    parser.add_argument("--source", type=Path, default=ROOT / "host/nn_audio.c")
    args = parser.parse_args()
    spec = importlib.util.spec_from_file_location("audio_block_helper", ROOT / "tests/test_audio_deadline.py")
    helper = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(helper)
    source = args.source.read_text(encoding="utf-8")
    constants = []
    for name in ("FRAME", "RATE", "AU_MAGIC", "MAX_VOICES", "MAX_MIXES", "MAX_SPLITTERS", "MAX_SPLIT_DESTS",
                 "MAX_CH", "MAX_BUF", "MAX_WB", "MAX_REL"):
        matches = re.findall(r"^#define " + name + r"\s+[^\n]+", source, re.M)
        assert len(matches) == 1, name
        constants.extend(matches)
    types = source[source.index("enum { K_VOICE"):source.index("static CRITICAL_SECTION lock;")]
    effects = source[source.index("/* ---- I3DL2 reverb (on a sub mix"):source.index("/* ---- the mixer")]
    queue = source[source.index("enum { OP_VOICE_RELEASE"):source.index("static int64_t last_update_ns;")]
    device = source[source.index("static float device_volume"):source.index("static void ret_float(Ctx *c, float f);")]
    actual = ["\n".join(constants), types, """
static Voice voices[MAX_VOICES];
static Mix mixes[MAX_MIXES];
static Splitter splitters[MAX_SPLITTERS];
static int sink_mix = -1;
static void release_wb(Voice *voice, uint64_t buffer) { (void)voice; (void)buffer; }
static void ret_float(Ctx *c, float f);
""", effects, queue, device]
    actual.extend(helper.block(source, marker) for marker in BLOCKS)
    actual.extend(helper.block(source, "HLE(" + name + ")") for name in HLES)
    flags = subprocess.CREATE_NO_WINDOW | subprocess.BELOW_NORMAL_PRIORITY_CLASS if os.name == "nt" else 0
    with tempfile.TemporaryDirectory(prefix="audio-effects-") as temporary:
        folder = Path(temporary)
        (folder / "actual_audio_effects.inc").write_text("\n\n".join(actual), encoding="utf-8")
        executable = folder / "fixture.exe"
        compile_ = [args.cc, "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function",
                    "-I" + str(folder), str(ROOT / "tests/audio_effects_test.c"), "-lm", "-o", str(executable)]
        for command in (compile_, [str(executable)]):
            result = subprocess.run(command, creationflags=flags, capture_output=True, text=True,
                                    encoding="utf-8", errors="replace", timeout=60)
            print(result.stdout, end="")
            print(result.stderr, end="", file=sys.stderr)
            if result.returncode:
                raise SystemExit(result.returncode)


if __name__ == "__main__":
    main()
