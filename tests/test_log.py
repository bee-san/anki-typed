"""The log of typed answers, on a scratch collection with Anki's own backend.

Run with Anki's packages on the path; see the README.
"""
import importlib.util
import pathlib
import sqlite3
import sys
import tempfile
import unittest

import anki.collection  # first: it settles anki's own import order
from anki.collection import Collection
from anki.scheduler_pb2 import CardAnswer

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "anki" / "typed"

# The package without its __init__, which needs Anki's window.
_spec = importlib.util.spec_from_file_location(
    "typed", PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)]
)
sys.modules["typed"] = importlib.util.module_from_spec(_spec)
from typed import log  # noqa: E402

FIELDS = ["Expression", "ExpressionReading", "AcceptedReadings"]


class Log(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.folder.name)
        self.col = Collection(str(root / "collection.anki2"))
        self.database = root / "user_files" / "typed_answers.db"

        models = self.col.models
        notetype = models.new(log.NOTE_TYPE)
        for name in FIELDS:
            models.add_field(notetype, models.new_field(name))
        template = models.new_template("Typed reading")
        template["qfmt"] = "{{Expression}}{{type:ExpressionReading}}"
        template["afmt"] = "{{type:ExpressionReading}}"
        models.add_template(notetype, template)
        models.add(notetype)

        note = self.col.new_note(models.by_name(log.NOTE_TYPE))
        note["Expression"] = "殿下"
        note["ExpressionReading"] = "でんか"
        note["AcceptedReadings"] = "でんか/てんが"
        self.col.add_note(note, self.col.decks.id("Type"))
        self.note = note
        self.card = note.cards()[0]

    def tearDown(self):
        self.col.close()
        self.folder.cleanup()

    def answer(self, rating):
        self.card.start_timer()
        states = self.col.sched.get_scheduling_states(self.card.id)
        self.col.sched.answer_card(self.col.sched.build_answer(card=self.card, states=states, rating=rating))

    def rows(self):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute("SELECT * FROM answers ORDER BY review").fetchall()
        finally:
            connection.close()

    def test_keeps_the_typed_text_with_the_review_it_made(self):
        self.answer(CardAnswer.AGAIN)
        log.add(self.database, self.col, self.card, self.note, "てんか")

        review, ease, taken = self.col.db.first("SELECT id, ease, time FROM revlog")
        self.assertEqual(ease, 1)
        self.assertEqual(
            self.rows(),
            [(review, self.card.id, self.note.id, "殿下", "でんか", "でんか/てんが", "てんか", 1, taken)],
        )

    def test_each_answer_to_a_card_is_its_own_row(self):
        self.answer(CardAnswer.AGAIN)
        log.add(self.database, self.col, self.card, self.note, "")
        self.answer(CardAnswer.GOOD)
        log.add(self.database, self.col, self.card, self.note, "でんか")

        reviews = self.col.db.list("SELECT id FROM revlog ORDER BY id")
        self.assertEqual(
            [(row[0], row[6], row[7]) for row in self.rows()],
            [(reviews[0], "", 1), (reviews[1], "でんか", 3)],
        )

    def test_a_box_that_was_never_read_is_kept_as_null(self):
        self.answer(CardAnswer.GOOD)
        log.add(self.database, self.col, self.card, self.note, None)

        self.assertIsNone(self.rows()[0][6])


if __name__ == "__main__":
    unittest.main()
