"""(raiders) Splatoon Raiders' lift-time patches (games/raiders/game.py LIFT_PATCHES): none. The same hooks as
games/oot/patches.py, each doing nothing, so the lift runs no other game's patch. A patch for this game goes here."""
TEXT_EDITS = False   # (nx2/chunks.py edit_c: no edits of the written C but the page-mark groups)


def install(L, img, main_build=""):
    """Before discovery: nothing to add to the lifter"""


def supported(meta, standalone):
    """No build has required edits"""
    return False


def touches(text):
    """No edit changes any function: every function may have locals"""
    return False


def mentioned_addresses():
    """No edit pins a place"""
    return set()
