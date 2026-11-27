"""A game controller's buttons.

Windows says which buttons are held on each controller it takes for an Xbox
one (XInput): Xbox pads, 8BitDo pads in their X-input mode, the pad of a
handheld. The add-on asks while the deck list, a deck's overview or the
reviewer shows, and acts on the buttons that have just gone down. Nothing
here imports aqt, so tests can run it.
"""
import ctypes

# The bits of XInput's wButtons. The face buttons are named by where they
# sit, since Xbox and Nintendo pads print different letters on them.
BUTTONS = {
    "dpad_up": 0x0001,
    "dpad_down": 0x0002,
    "dpad_left": 0x0004,
    "dpad_right": 0x0008,
    "start": 0x0010,
    "back": 0x0020,
    "left_stick": 0x0040,
    "right_stick": 0x0080,
    "left_bumper": 0x0100,
    "right_bumper": 0x0200,
    "bottom": 0x1000,
    "right": 0x2000,
    "left": 0x4000,
    "top": 0x8000,
}


class _Gamepad(ctypes.Structure):
    _fields_ = [
        ("buttons", ctypes.c_ushort),
        ("left_trigger", ctypes.c_ubyte),
        ("right_trigger", ctypes.c_ubyte),
        ("left_x", ctypes.c_short),
        ("left_y", ctypes.c_short),
        ("right_x", ctypes.c_short),
        ("right_y", ctypes.c_short),
    ]


class _State(ctypes.Structure):
    _fields_ = [("packet", ctypes.c_ulong), ("gamepad", _Gamepad)]


def held():
    """The buttons held now, on any of the four controllers Windows can have."""
    state = _State()
    buttons = 0
    for slot in range(4):
        if ctypes.windll.xinput1_4.XInputGetState(slot, ctypes.byref(state)) == 0:
            buttons |= state.gamepad.buttons
    return buttons


def pressed(before, now):
    """The names of the buttons held now that weren't held before."""
    return [name for name, bit in BUTTONS.items() if now & ~before & bit]


def rows(tree):
    """The decks the deck list shows, top to bottom, from the tree it drew:
    a deck that is folded shut hides the decks inside it."""
    for deck in tree.children:
        yield deck.deck_id
        if not deck.collapsed:
            yield from rows(deck)


def step(shown, current, by):
    """The deck `by` rows from the current one, stopping at the ends of the
    list. From a deck that isn't showing, the first row."""
    if current not in shown:
        return shown[0]
    return shown[min(max(shown.index(current) + by, 0), len(shown) - 1)]
