"""The controller's buttons: which ones have just gone down, and where the
d-pad takes the deck list's highlight."""
import importlib.util
import pathlib
import sys
import unittest
from types import SimpleNamespace

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "anki" / "typed"

# The package without its __init__, which needs Anki's window.
if "typed" not in sys.modules:
    _spec = importlib.util.spec_from_file_location(
        "typed", PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)]
    )
    sys.modules["typed"] = importlib.util.module_from_spec(_spec)
from typed import controller  # noqa: E402

BOTTOM = controller.BUTTONS["bottom"]
RIGHT = controller.BUTTONS["right"]


class Pressed(unittest.TestCase):
    def test_a_held_button_counts_once(self):
        self.assertEqual(controller.pressed(0, BOTTOM), ["bottom"])
        self.assertEqual(controller.pressed(BOTTOM, BOTTOM), [])
        self.assertEqual(controller.pressed(BOTTOM, 0), [])

    def test_a_second_button_counts_beside_a_held_one(self):
        self.assertEqual(controller.pressed(BOTTOM, BOTTOM | RIGHT), ["right"])


def deck(deck_id, *children, collapsed=False):
    return SimpleNamespace(deck_id=deck_id, children=list(children), collapsed=collapsed)


class DeckList(unittest.TestCase):
    def test_a_folded_deck_hides_the_decks_inside_it(self):
        tree = deck(0, deck(1, deck(2), deck(3)), deck(4, deck(5), collapsed=True), deck(6))
        self.assertEqual(list(controller.rows(tree)), [1, 2, 3, 4, 6])

    def test_the_highlight_stops_at_the_ends(self):
        shown = [1, 2, 3]
        self.assertEqual(controller.step(shown, 2, 1), 3)
        self.assertEqual(controller.step(shown, 3, 1), 3)
        self.assertEqual(controller.step(shown, 1, -1), 1)

    def test_from_a_hidden_deck_the_highlight_goes_to_the_first_row(self):
        self.assertEqual(controller.step([1, 4, 6], 5, 1), 1)


class Held(unittest.TestCase):
    def test_windows_answers(self):
        self.assertIsInstance(controller.held(), int)


if __name__ == "__main__":
    unittest.main()
