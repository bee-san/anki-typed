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

FIELDS = [
    "Expression", "ExpressionFurigana", "ExpressionReading", "ExpressionAudio", "Sentence", "SentenceFurigana",
    "SentenceAudio", "Picture",
]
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
頷く\t頷|うなず く
"""
DAY = 86400 * 1000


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

    def word(self, text, reading, typed=False, interval=None, misses=0, suspended=False, clip=False):
        """A note with one card: typed puts it in the typed decks, interval
        makes it a review card, clip gives it a picture, a sentence and audio."""
        note = self.col.new_note(self.col.models.by_name(families.TYPED if typed else "Kiku"))
        note["Expression"], note["ExpressionReading"] = text, reading
        if clip:
            note["ExpressionAudio"] = f"[sound:{text}.ogg]"
            note["Picture"] = f'<img src="{text}.avif">'
            note["SentenceAudio"] = f"[sound:{text}.opus]"
            note["Sentence"] = f"<b>{text}</b>だ"
        self.col.add_note(note, self.col.decks.id("Type::Trainee" if typed else "Mining"))
        card = note.cards()[0]
        if interval is not None:
            card.type = card.queue = 2
            card.ivl = interval
        if suspended:
            card.queue = -1
        self.col.update_card(card)
        for _ in range(misses):
            self.review(card, 1, self.next_review)
            self.next_review += 1
        return note

    def review(self, card, ease, at):
        self.col.db.execute("INSERT INTO revlog VALUES (?, ?, -1, ?, 0, 0, 0, 1000, 0)", at, card.id, ease)

    def known(self):
        return families.Families(self.col, self.data)

    def cards(self):
        return self.known().cards()

    def test_a_sound_that_problem_words_share_gets_a_card(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        self.word("結局", "けっきょく", typed=True, interval=1, suspended=True)
        self.word("結論", "けつろん", interval=30)

        (card,) = self.cards()
        self.assertEqual(
            {name: card[name] for name in ("Expression", "ExpressionReading", "AcceptedReadings", "ExpressionFurigana")},
            {"Expression": "結", "ExpressionReading": "けつ", "AcceptedReadings": "けつ", "ExpressionFurigana": "結[けつ]"},
        )
        self.assertEqual(card["Hint"], "結論 · 結果 · 結局")
        self.assertEqual(card["MainDefinition"], "結果 けっか<br>結局 けっきょく<br>結論 けつろん")

    def test_a_card_carries_the_clips_of_its_words_worst_first(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=6, clip=True)
        self.word("結局", "けっきょく", typed=True, interval=1, misses=9, clip=True)
        self.word("結論", "けつろん", interval=30)  # no picture, so no clip

        (card,) = self.cards()
        self.assertEqual(card["ExpressionAudio"], "[sound:結局.ogg][sound:結果.ogg]")
        self.assertEqual(card["Picture"], '<img data-group-id="2" src="結局.avif"><img data-group-id="1" src="結果.avif">')
        self.assertEqual(
            card["SentenceAudio"],
            '<span data-group-id="2">[sound:結局.opus]</span><span data-group-id="1">[sound:結果.opus]</span>',
        )
        self.assertEqual(
            card["Sentence"], '<span data-group-id="2"><b>結局</b>だ</span><span data-group-id="1"><b>結果</b>だ</span>'
        )
        self.assertEqual(card["SentenceFurigana"], card["Sentence"])
        self.assertEqual(
            card["MiscInfo"], '<span data-group-id="2">結局 けっきょく</span><span data-group-id="1">結果 けっか</span>'
        )

    def test_a_word_that_was_never_studied_is_not_in_a_family(self):
        self.word("結局", "けっきょく", typed=True, interval=1, misses=6)
        self.word("結論", "けつろん")

        self.assertEqual(self.cards(), [])

    def test_a_family_without_a_problem_word_gets_no_card(self):
        self.word("結果", "けっか", typed=True, interval=1, misses=4)
        self.word("結局", "けっきょく", typed=True, suspended=True)  # suspended before it was ever studied
        self.word("結論", "けつろん", interval=30)

        self.assertEqual(self.cards(), [])

    def test_a_sound_with_three_known_words_gets_no_card(self):
        self.word("安全", "あんぜん", typed=True, interval=1, misses=9)
        known = [
            self.word(text, reading, interval=1).cards()[0]
            for text, reading in (("全力", "ぜんりょく"), ("全部", "ぜんぶ"), ("全員", "ぜんいん"))
        ]
        now = self.col.sched.day_cutoff * 1000 - DAY // 2  # the middle of today
        for card in known:
            self.review(card, 3, now + card.id % 1000)  # right at first sight

        self.assertEqual(self.cards(), [])
        self.assertEqual(self.known().learned(), 3)

    def test_a_long_interval_does_not_make_a_word_known(self):
        self.word("安全", "あんぜん", typed=True, interval=1, misses=9)
        known = [
            self.word(text, reading, interval=30).cards()[0]
            for text, reading in (("全力", "ぜんりょく"), ("全部", "ぜんぶ"), ("全員", "ぜんいん"))
        ]
        now = self.col.sched.day_cutoff * 1000 - DAY // 2
        for card in known:
            self.review(card, 3, now - DAY + card.id % 1000)
            self.review(card, 1, now + card.id % 1000)  # missed today

        self.assertEqual([card["Expression"] for card in self.cards()], ["全"])
        self.assertEqual(self.known().learned(), 0)

    def test_a_single_kanji_is_a_word_of_its_own(self):
        self.word("安全", "あんぜん", typed=True, interval=1, misses=9)
        self.word("全", "ぜん", interval=30)
        self.word("全部", "ぜんぶ", interval=3)

        self.assertEqual([card["Hint"] for card in self.cards()], ["全 · 全部 · 安全"])

    def test_a_phrase_that_holds_a_word_is_not_another_word(self):
        self.word("普段", "ふだん", typed=True, interval=1, misses=9)
        self.word("普段から", "ふだんから", interval=30)

        known = self.known()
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

        known = self.known()
        self.assertEqual(known.line("結果", "けっか"), [("結", "けつ", ["結論", "結局"]), ("果", "か", [])])
        self.assertEqual(known.line("全", "ぜん"), [])  # it would only repeat the reading
        self.assertEqual(known.line("歩く", "あるく"), [])  # not one of the words

    def test_adding_cards_makes_the_deck_once_and_keeps_the_cards_up_to_date(self):
        preset = self.col.decks.add_config_returning_id("Type")
        parent = self.col.decks.get(self.col.decks.id("Type"))
        parent["conf"] = preset
        self.col.decks.save(parent)
        self.word("結果", "けっか", typed=True, interval=1, misses=6, clip=True)
        self.word("結局", "けっきょく", typed=True, interval=1, misses=6)
        typed = self.col.models.by_name(families.TYPED)["id"]
        offered = self.col.get_aux_notetype_config(typed, "lastDeck")

        undo = self.col.add_custom_undo_entry("Typed’s daily step")
        self.assertEqual(families.add_cards(self.col, self.known()), (1, 0))
        self.col.merge_undo_entries(undo)
        self.assertEqual(self.col.undo_status().undo, "Typed’s daily step")
        self.assertEqual(families.add_cards(self.col, self.known()), (0, 0))

        deck = self.col.decks.by_name(families.FAMILY_DECK)
        self.assertEqual((deck["conf"], deck["newLimit"]), (preset, families.NEW_A_DAY))
        self.assertEqual(self.col.get_aux_notetype_config(typed, "lastDeck"), offered)
        (note_id,) = self.col.find_notes("tag:family")
        note = self.col.get_note(note_id)
        self.assertEqual((note["Expression"], note["ExpressionReading"], note["Hint"]), ("結", "けつ", "結局 · 結果"))
        self.assertEqual(note["Picture"], '<img data-group-id="1" src="結果.avif">')
        self.assertEqual([card.did for card in note.cards()], [deck["id"]])

        # The family card is not a word, and a newly studied word joins the family.
        self.word("結論", "けつろん", interval=30)
        self.assertEqual(families.add_cards(self.col, self.known()), (0, 1))
        self.assertEqual(self.col.get_note(note_id)["Hint"], "結論 · 結局 · 結果")

        # What another program put on the card is taken off again.
        note = self.col.get_note(note_id)
        note["Picture"] = '<img src="scream.avif">'
        note.add_tag("telly")
        self.col.update_note(note)
        self.assertEqual(families.add_cards(self.col, self.known()), (0, 1))
        note = self.col.get_note(note_id)
        self.assertEqual((note["Picture"], note.tags), ('<img data-group-id="1" src="結果.avif">', ["family"]))

    def test_a_sound_is_learned_after_two_days_right_or_at_first_sight(self):
        card = self.word("結論", "けつろん").cards()[0]
        now = self.col.sched.day_cutoff * 1000 - DAY // 2  # the middle of today

        self.assertFalse(families._learned(self.col, card.id))  # never seen
        self.review(card, 1, now - 2 * DAY)
        self.review(card, 3, now - 2 * DAY + 60_000)  # right later the same day doesn't count
        self.assertFalse(families._learned(self.col, card.id))
        self.review(card, 3, now - DAY)
        self.assertFalse(families._learned(self.col, card.id))  # one day right, the day before wrong
        self.review(card, 2, now)
        self.assertTrue(families._learned(self.col, card.id))

        other = self.word("結果", "けっか").cards()[0]
        self.review(other, 3, now + 1)
        self.assertTrue(families._learned(self.col, other.id))  # known at first sight

    def test_parked_words_come_back_once_their_sounds_are_learned(self):
        now = self.col.sched.day_cutoff * 1000 - DAY // 2
        waiting = self.word("結局", "けっきょく", typed=True, interval=1, misses=9, suspended=True)
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        hard = self.word("頷く", "うなずく", typed=True, interval=1, misses=30, suspended=True)
        easy = self.word("全力", "ぜんりょく", typed=True, interval=1, misses=7, suspended=True)
        unmet = self.word("全部", "ぜんぶ", typed=True, suspended=True)
        families.add_cards(self.col, self.known())
        (family_id,) = self.col.find_notes("tag:family")
        family = self.col.get_note(family_id).cards()[0]

        def parked(note):
            return note.cards()[0].queue == -1

        # 結局 waits for 結 けつ; the others have no family card to wait for, least missed first.
        self.assertEqual(families.bring_back(self.col, self.known(), 1), ["全力"])
        self.assertEqual([parked(note) for note in (waiting, hard, easy, unmet)], [True, True, False, True])

        self.review(family, 3, now)  # known at first sight
        self.assertEqual(families.bring_back(self.col, self.known(), 5), ["結局", "頷く"])
        self.assertEqual([parked(note) for note in (waiting, hard, easy, unmet)], [False, False, False, True])
        self.assertEqual(families.bring_back(self.col, self.known(), 5), [])

    def test_a_parked_family_card_comes_back_first(self):
        self.word("結局", "けっきょく", typed=True, interval=1, misses=9, suspended=True)
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        families.add_cards(self.col, self.known())
        (family_id,) = self.col.find_notes("tag:family")
        self.col.sched.suspend_cards([card.id for card in self.col.get_note(family_id).cards()])

        self.assertEqual(families.bring_back(self.col, self.known(), 1), ["結"])
        self.assertEqual(self.col.get_note(family_id).cards()[0].queue, 0)

    def test_without_family_cards_they_are_put_away_and_no_word_waits(self):
        waiting = self.word("結局", "けっきょく", typed=True, interval=1, misses=9, suspended=True)
        self.word("結果", "けっか", typed=True, interval=1, misses=6)
        families.add_cards(self.col, self.known())
        (family_id,) = self.col.find_notes("tag:family")

        self.assertEqual(families.put_away(self.col), 1)
        self.assertEqual(families.put_away(self.col), 0)
        # 結 けつ isn't learned, and 結局 comes back all the same. The family card stays parked.
        self.assertEqual(families.bring_back(self.col, self.known(), 5, family_cards=False), ["結局"])
        self.assertEqual(waiting.cards()[0].queue, 2)
        self.assertEqual(self.col.get_note(family_id).cards()[0].queue, -1)
        self.assertEqual(families.bring_back(self.col, self.known(), 5, family_cards=False), [])


if __name__ == "__main__":
    unittest.main()
