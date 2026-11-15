"""The limit on misses in a day, on a scratch collection with Anki's own backend.

Run with Anki's packages on the path; see the README.
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

import anki.collection  # first: it settles anki's own import order
from anki.collection import Collection
from anki.scheduler_pb2 import CardAnswer

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "anki" / "typed"

# The package without its __init__, which needs Anki's window.
if "typed" not in sys.modules:
    _spec = importlib.util.spec_from_file_location(
        "typed", PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)]
    )
    sys.modules["typed"] = importlib.util.module_from_spec(_spec)
from typed import misses  # noqa: E402


class Misses(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.col = Collection(str(pathlib.Path(self.folder.name) / "collection.anki2"))
        note = self.col.new_note(self.col.models.by_name("Basic"))
        note["Front"] = "結局"
        self.col.add_note(note, self.col.decks.id("Type"))
        self.card = note.cards()[0]

    def tearDown(self):
        self.col.close()
        self.folder.cleanup()

    def answer(self, rating):
        self.card.start_timer()
        states = self.col.sched.get_scheduling_states(self.card.id)
        self.col.sched.answer_card(self.col.sched.build_answer(card=self.card, states=states, rating=rating))
        self.card.load()

    def test_the_second_miss_of_the_day_buries_the_card(self):
        self.answer(CardAnswer.AGAIN)
        self.assertFalse(misses.limit(self.col, self.card, 2))
        self.answer(CardAnswer.GOOD)
        self.assertFalse(misses.limit(self.col, self.card, 2))
        self.assertGreaterEqual(self.col.get_card(self.card.id).queue, 0)

        self.answer(CardAnswer.AGAIN)
        self.assertTrue(misses.limit(self.col, self.card, 2))
        self.assertEqual(self.col.get_card(self.card.id).queue, -3)  # buried by hand, until tomorrow

    def test_one_undo_takes_back_the_miss_and_the_burying(self):
        self.answer(CardAnswer.AGAIN)
        self.answer(CardAnswer.AGAIN)
        misses.limit(self.col, self.card, 2)

        self.assertEqual(self.col.undo_status().undo, "Answer Card")
        self.col.undo()
        self.assertGreaterEqual(self.col.get_card(self.card.id).queue, 0)
        self.assertEqual(misses.today(self.col, self.card.id), 1)

    def test_yesterdays_misses_dont_count(self):
        began = (self.col.sched.day_cutoff - 86400) * 1000
        for at in (began - 2000, began - 1000):
            self.col.db.execute("INSERT INTO revlog VALUES (?, ?, -1, 1, 0, 0, 0, 1000, 0)", at, self.card.id)
        self.answer(CardAnswer.AGAIN)

        self.assertEqual(misses.today(self.col, self.card.id), 1)
        self.assertFalse(misses.limit(self.col, self.card, 2))


if __name__ == "__main__":
    unittest.main()
