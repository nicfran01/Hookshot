"""(raiders) Ocarina of Time's lift-time patches, reached through the per-game layer (games/oot/game.py LIFT_PATCHES; nx2/lift.py
and nx2/chunks.py ask these). Upstream's modules, unchanged, in upstream's order (T22d: Longshot's lift asks more of them):

    install(L, img, main_build)          before discovery: nx2/oot_wide.py, oot_fov.py, oot_shadow.py, oot_shadow_fit.py and
                                         oot_jitter.py add C after some of main's instructions (each checks its sites' words and
                                         leaves out what differs; the three with a build id are its build's alone)
    supported(meta, standalone)          the gate lift.py had: the standalone lift of main build oot_patches.LIFE_BUILD_ID
    touches(text)                        nx2/guest_locals.py: whether the text edits would change this lifted function
    mentioned_addresses()                nx2/fastfp.py, guest_locals.py: the guest addresses the edits pin their places to
    TEXT_EDITS                           True: nx2/chunks.py edit_c runs nx2/oot_patches.py's edits of the written C (patch_file,
                                         report, output_size_file, check_output_size), then the page-mark groups

The oot_* modules are imported when called, as lift.py and chunks.py did, so this file loads with the standard library alone.
"""
TEXT_EDITS = True


def install(L, img, main_build=""):
    import oot_wide   # (longshot) widescreen and ultrawide: C after a few of the game's instructions
    oot_wide.install(L, img)
    import oot_fov   # (the gameplay lens, before projection and culling are built)
    oot_fov.install(L, img, main_build)
    import oot_shadow   # (the sun's shadow resolution, after the game sizes its cascades)
    oot_shadow.install(L, img, main_build)
    import oot_shadow_fit   # (the sun's nearest cascade kept steady: a world-fixed basis, a square on whole texels)
    oot_shadow_fit.install(L, img, main_build)
    import oot_jitter   # (the temporal upscalers' camera jitter, DLSS's and FSR 3.1's: none unless one runs, host/rx_backend.c)
    oot_jitter.install(L, img)


def supported(meta, standalone):
    import oot_patches
    main_build = next((m["build_id"] for m in meta["modules"] if m["name"] == "main"), "")
    return bool(standalone) and main_build == oot_patches.LIFE_BUILD_ID


def touches(text):
    import oot_patches
    return oot_patches.touches(text)


def mentioned_addresses():
    import oot_patches
    return oot_patches.mentioned_addresses()
