"""The controller's buttons: which ones have just gone down."""
import importlib.util
import pathlib
import sys
import unittest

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


class Held(unittest.TestCase):
    def test_windows_answers(self):
        self.assertIsInstance(controller.held(), int)


if __name__ == "__main__":
    unittest.main()
