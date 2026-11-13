"""Kanji families, on a scratch collection with Anki's own backend.

Run with Anki's packages on the path; see the README.
"""
import gzip
import importlib.util
import pathlib
import sys
import tempfile
import unittest

import anki.collection  # first: it settles anki's own import order
from anki.collection import Collection

ROOT = pathlib.Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "anki" / "typed"

# The package without its __init__, which needs Anki's window.
if "typed" not in sys.modules:
    _spec = importlib.util.spec_from_file_location(
        "typed", PACKAGE / "__init__.py", submodule_search_locations=[str(PACKAGE)]
    )
    sys.modules["typed"] = importlib.util.module_from_spec(_spec)
from typed import families  # noqa: E402

FIELDS = ["Expression", "ExpressionFurigana", "ExpressionReading"]
TYPED_FIELDS = FIELDS + ["AcceptedReadings", "Hint", "MainDefinition", "MiscInfo"]
FURIGANA = """\
全\t全|ぜん
全力\t全|ぜん 力|りょく
全部\t全|ぜん 部|ぶ
全員\t全|ぜん 員|いん
安全\t安|あん 全|ぜん
敵\t敵|てき
素敵\t素|す 敵|てき
普段\t普|ふ 段|だん
普段から\t普|ふ 段|だん から
結局\t結|けっ|けつ 局|きょく
結果\t結|けっ|けつ 果|か
結論\t結|けつ 論|ろん
"""


class Families(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        root = pathlib.Path(self.folder.name)
        self.col = Collection(str(root / "collection.anki2"))
        self.data = root / "furigana.txt.gz"
        with gzip.open(self.data, "wt", encoding="utf-8") as handle:
            handle.write(FURIGANA)

        models = self.col.models
        for name, fields in (("Kiku", FIELDS), (families.TYPED, TYPED_FIELDS)):
            notetype = models.new(name)
            for field in fields:
                models.add_field(notetype, models.new_field(field))
            template = models.new_template("Typed reading")
            template["qfmt"] = "{{Expression}}"
            template["afmt"] = "{{ExpressionReading}}"
            models.add_template(notetype, template)
            models.add(notetype)
        self.next_review = 1

    def tearDown(self):
        self.col.close()
        self.folder.cleanup()

    def word(self, text, reading, typed=False, interval=None, misses=0, suspended=False):
        """A note with one card: typed puts it in the typed decks, interval makes it a review card."""
        note = self.col.new_note(self.col.models.by_name(families.TYPED if typed else "Kiku"))
        note["Expression"], note["ExpressionReading"] = text, reading
        self.col.add_note(note, self.col.decks.id("Type::Trainee" if typed else "Mining"))
        card = note.cards()[0]
        if interval is not None:
            card.type = card.queue = 2
            card.ivl = interval
        if suspended:
            card.queue = -1
        self.col.update_card(card)
        for _ in range(misses):
            self.col.db.execute("INSERT INTO revlog VALUES (?, ?, -1, 1, 0, 0, 0, 1000, 0)", self.next_review, card.id)
            self.next_review += 1
        return note

    def cards(self):
        return families.Families(self.col, self.data).cards()

    def test_a_sound_that_problem_words_share_gets_a_card(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        self.word("結局", "けっきょく", typed=True, interval=1, suspended=True)
        self.word("結論", "けつろん", interval=30)

        self.assertEqual(
            self.cards(),
            [
                {
                    "Expression": "結",
                    "ExpressionReading": "けつ",
                    "AcceptedReadings": "けつ",
                    "ExpressionFurigana": "結[けつ]",
                    "Hint": "結論 · 結果 · 結局",
                    "MainDefinition": "結果 けっか<br>結局 けっきょく<br>結論 けつろん",
                    "MiscInfo": "Family",
                }
            ],
        )

    def test_a_word_that_was_never_studied_is_not_in_a_family(self):
        self.word("結局", "けっきょく", typed=True, interval=1, misses=6)
        self.word("結論", "けつろん")

        self.assertEqual(self.cards(), [])

    def test_a_family_without_a_problem_word_gets_no_card(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=4)
        self.word("結論", "けつろん", interval=30)

        self.assertEqual(self.cards(), [])

    def test_a_sound_with_three_known_words_gets_no_card(self):
        self.word("安全", "あんぜん", typed=True, interval=1, misses=9)
        for text, reading in (("全力", "ぜんりょく"), ("全部", "ぜんぶ"), ("全員", "ぜんいん")):
            self.word(text, reading, interval=21)

        self.assertEqual(self.cards(), [])

    def test_a_single_kanji_is_a_word_of_its_own(self):
        self.word("安全", "あんぜん", typed=True, interval=1, misses=9)
        self.word("全", "ぜん", interval=30)
        self.word("全部", "ぜんぶ", interval=3)

        self.assertEqual([card["Hint"] for card in self.cards()], ["全 · 全部 · 安全"])

    def test_a_phrase_that_holds_a_word_is_not_another_word(self):
        self.word("普段", "ふだん", typed=True, interval=1, misses=9)
        self.word("普段から", "ふだんから", interval=30)

        known = families.Families(self.col, self.data)
        self.assertEqual(known.cards(), [])
        self.assertEqual(known.line("普段", "ふだん"), [("普", "ふ", []), ("段", "だん", [])])

    def test_no_card_when_a_typed_word_is_the_kanji_itself(self):
        self.word("敵", "てき", typed=True, interval=1, misses=9)
        self.word("素敵", "すてき", typed=True, interval=1, misses=9)

        self.assertEqual(self.cards(), [])

    def test_the_line_after_a_miss(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        self.word("結局", "けっきょく", typed=True, interval=1, misses=6)
        self.word("結論", "ケツロン", interval=30)
        self.word("全", "ぜん", typed=True)

        known = families.Families(self.col, self.data)
        self.assertEqual(known.line("結果", "けっか"), [("結", "けつ", ["結論", "結局"]), ("果", "か", [])])
        self.assertEqual(known.line("全", "ぜん"), [])  # it would only repeat the reading
        self.assertEqual(known.line("頷く", "うなずく"), [])  # not one of the words

    def test_adding_cards_makes_the_deck_once_and_keeps_the_cards_up_to_date(self):
        preset = self.col.decks.add_config_returning_id("Type")
        parent = self.col.decks.get(self.col.decks.id("Type"))
        parent["conf"] = preset
        self.col.decks.save(parent)
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        self.word("結局", "けっきょく", typed=True, interval=1, misses=6)
        typed = self.col.models.by_name(families.TYPED)["id"]
        offered = self.col.get_aux_notetype_config(typed, "lastDeck")

        undo = self.col.add_custom_undo_entry("Add family cards")
        self.assertEqual(families.add_cards(self.col, self.data), (1, 0))
        self.col.merge_undo_entries(undo)
        self.assertEqual(self.col.undo_status().undo, "Add family cards")
        self.assertEqual(families.add_cards(self.col, self.data), (0, 0))

        deck = self.col.decks.by_name(families.FAMILY_DECK)
        self.assertEqual((deck["conf"], deck["newLimit"]), (preset, families.NEW_A_DAY))
        self.assertEqual(self.col.get_aux_notetype_config(typed, "lastDeck"), offered)
        (note_id,) = self.col.find_notes("tag:family")
        note = self.col.get_note(note_id)
        self.assertEqual((note["Expression"], note["ExpressionReading"], note["Hint"]), ("結", "けつ", "結局 · 結果"))
        self.assertEqual([card.did for card in note.cards()], [deck["id"]])

        # The family card is not a word, and a newly studied word joins the family.
        self.word("結論", "けつろん", interval=30)
        self.assertEqual(families.add_cards(self.col, self.data), (0, 1))
        self.assertEqual(self.col.get_note(note_id)["Hint"], "結論 · 結局 · 結果")


if __name__ == "__main__":
    unittest.main()
