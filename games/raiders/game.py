"""(raiders) Splatoon Raiders (Switch 2), base game. Plain data: no imports, read by nx2/game.py
(docs/plans/03-architecture.md section 3)."""

ID = "raiders"
TITLE = "Raiders Recomp"   # (the window title and launcher name: no Nintendo marks)
PROGRAM_ID = 0x0400380020056000
# main's build id (the NSO's first 20 id bytes, lower-case hex) -> display version. The first entry is the pinned one.
BUILDS = {"abb30e2fb1cdf3bf618a0da346b6e4274ea1e4f5": "1.0.0 (base)"}
MODULES = ("rtld", "main", "subsdk0", "sdk")
SDK = "21.4.4"
# (System/RegionLangMask.txt's 13 region languages, as the codes of host/nn_applet.c's table: each is one of its 16. The
# runtime's pt-BR, pl and ru are not among the game's)
LANGUAGES = [("ja", "Japanese"), ("en-US", "English (US)"), ("es-419", "Spanish (Latin America)"),
             ("fr-CA", "French (Canada)"), ("en-GB", "English (UK)"), ("es", "Spanish (Spain)"),
             ("fr", "French (France)"), ("de", "German"), ("it", "Italian"), ("nl", "Dutch"),
             ("ko", "Korean"), ("zh-Hans", "Chinese (Simplified)"), ("zh-Hant", "Chinese (Traditional)")]
ROMFS_MIN_FILES = 46_000             # (T05: the base game has 46,338, not counting *.part and dotfiles: nx2/romfs_check.py)
ROMFS_MIN_BYTES = 13_559_000_000     # (T05: it has 13,627,981,317 bytes, 12.69 GiB: this is 0.5% below)
ZS_DICTIONARY = None                 # (T05: no Pack/ZsDic.pack.zs. A record: the three readers look for the file)
DATA_DIR = "raiders-recomp"          # (T16: ~/.local/share/raiders-recomp)
EXE = "longshot"                     # (upstream's name until M8, T24; Hookshot's before T22d)
LIFT_PATCHES = "games.raiders.patches"   # (T06: its hooks do nothing until a patch is needed)
# (RX_VK_SKIP_PROG's default, gpu/vk/raiders_skip.h, which the renderer reads: the draw that hangs the Deck's GPU while a
# level loads, docs/plans/reports/gpu-hang-level-load.md. RX_VK_SKIP_PROG set replaces it; =- leaves out nothing)
SKIP_PROGRAMS = ("cffdbb02c4dfbd39",)
VISUAL_WORKAROUNDS = None            # (T07: off)
# (T22: looked for in work/, all optional. T22d: the renderer's own profile, longshot_vk.profdata, is the renderer's name for a
# recording of this checkout's play; the hot list, work/hot_funcs.txt, is staged by make_game.py hot_list_for)
PERF_FILES = ("hot_order.txt", "raiders_pieces.prof", "longshot_vk.profdata")
# (T22d) Not the play profiles the repository ships (assets/profiles/: Ocarina's hot list and renderer profile). Raiders'
# stay in the work folder (05-roadmap.md open question 3)
SHIPPED_PROFILES = False
# (T22d, offline) No address of Longshot's crash and performance report servers in the game folder (nx2/make_game.py); the
# runtime's own gates keep the crash window's Report and the performance statistics off for this game
UPSTREAM_REPORTS = False
# (T22b) Where host/raiders_time.c reads Raiders' game time (HOS_RAIDERS_TIME_LOG), for the build named: the clock reads in
# sead's framework frame and in the module system's update (the same numbers are in the C file: tests/test_raiders_time.py)
TIME_HOOKS = {"build": "abb30e2fb1cdf3bf618a0da346b6e4274ea1e4f5", "framework_clock_lr": 0x831d77a4,
              "modules_clock_lr": 0x83dcb3c8}
# (T21) The shipped pipeline state list: merged from the user's own play (nx2/pipeline_states.py --out work/pipeline_states.bin
# <lists>...) and kept in the work folder, never in git. Not upstream's assets/pipeline_states.bin.xz, which is Ocarina's
STATE_LIST = ("work", "pipeline_states.bin")
# (T11) nvnDeviceGetInteger answers where this game's NVN driver (sdk 21.4.4, sdk+0x659410, run under Unicorn with a zeroed
# device) differs from host/nvn_native.c devinfo[] (Mario Kart World's 21.4.0 driver). Ids it reads from device state, and the
# API minor version (deliberately 40 upstream), are not overrides: docs/plans/reports/T11-nvn2.md
NVN_DEVICE_INFO = {0x31: 0}          # GLSLC_MIN_SUPPORTED_GPU_CODE_MINOR_VERSION: 0 (the shared table: 5)
# (T19) OS-facing imports the sdk defines that run as its own lifted code, not as generated stubs (nx2/standalone.py
# sdk_lifted). nn::movie's Initialize / IsInitialized / Finalize are a reference count and a TLS slot under a mutex, with no
# service call (sdk+0x4b89a0..0x4b8b64); the movie library's MediaExtractor (lifted) runs after them.
SDK_LIFTED = ("_ZN2nn5movie10InitializeEv", "_ZN2nn5movie13IsInitializedEv", "_ZN2nn5movie8FinalizeEv")
