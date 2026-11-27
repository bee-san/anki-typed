"""The log of answers, on a scratch collection with Anki's own backend.

Run with Anki's packages on the path; see the README.
"""
import importlib.util
import json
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

    def rows(self, table="answers"):
        connection = sqlite3.connect(self.database)
        try:
            return connection.execute(f"SELECT * FROM {table} ORDER BY 1, 2").fetchall()
        finally:
            connection.close()

    def test_an_undone_answer_leaves_the_last_review_as_it_was(self):
        self.assertEqual(log.last(self.col, self.card.id), 0)
        self.answer(CardAnswer.AGAIN)
        before = log.last(self.col, self.card.id)
        self.assertEqual(before, self.col.db.scalar("SELECT id FROM revlog"))

        self.answer(CardAnswer.GOOD)
        self.assertGreater(log.last(self.col, self.card.id), before)
        self.col.undo()
        self.assertEqual(log.last(self.col, self.card.id), before)

    def test_keeps_the_typed_text_with_the_review_it_made(self):
        self.answer(CardAnswer.AGAIN)
        log.add(self.database, self.col, self.card, self.note, "てんか")

        review, ease, taken = self.col.db.first("SELECT id, ease, time FROM revlog")
        self.assertEqual(ease, 1)
        self.assertEqual(
            self.rows(),
            [(review, self.card.id, self.note.id, "殿下", "でんか", "でんか/てんが", "てんか", 1, taken, 1, "Type", None, 0)],
        )

    def test_keeps_the_box_the_deck_the_time_on_the_front_and_the_burying(self):
        self.answer(CardAnswer.AGAIN)
        log.add(self.database, self.col, self.card, self.note, None, box=False, front=2300, buried=True)

        self.assertEqual(self.rows()[0][6:], (None, 1, self.rows()[0][8], 0, "Type", 2300, 1))

    def test_a_log_from_before_gains_the_later_columns(self):
        self.database.parent.mkdir()
        connection = sqlite3.connect(self.database)
        connection.execute(log._ANSWERS)
        connection.execute("INSERT INTO answers VALUES (1, 2, 3, '結果', 'けっか', 'けっか', 'けか', 1, 4000)")
        connection.commit()
        connection.close()

        self.answer(CardAnswer.GOOD)
        log.add(self.database, self.col, self.card, self.note, "でんか", front=1500)

        old, new = self.rows()
        self.assertEqual(old, (1, 2, 3, "結果", "けっか", "けっか", "けか", 1, 4000, None, None, None, None))
        self.assertEqual(new[9:], (1, "Type", 1500, 0))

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

    def test_keeps_where_every_card_stands_today_and_the_settings(self):
        other = self.col.new_note(self.col.models.by_name("Basic"))
        other["Front"] = "not a typed card"
        self.col.add_note(other, self.col.decks.id("Type"))
        self.answer(CardAnswer.GOOD)
        self.col.sched.suspend_cards([self.card.id])
        config = {"misses_a_day": 2, "untyped_decks": ["Type"]}

        log.day(self.database, self.col, config)
        log.day(self.database, self.col, config)  # a second run the same day replaces the first

        today = self.col.sched.today
        self.card.load()
        self.assertEqual(
            self.rows("cards"),
            [
                (
                    today,
                    self.card.id,
                    "Type",
                    -1,
                    self.card.type,
                    self.card.due,
                    self.card.ivl,
                    1,
                    0,
                    self.col.db.scalar("SELECT data FROM cards WHERE id = ?", self.card.id),
                )
            ],
        )
        self.assertEqual([(day, json.loads(kept)) for day, kept in self.rows("days")], [(today, config)])


if __name__ == "__main__":
    unittest.main()
