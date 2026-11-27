"""Kanji families: the words that share a kanji and its sound.

A problem word is a word in the typed decks that is suspended or has been
missed MISSES times. A family is a kanji with one of its sounds, and the
studied words that have it: 結 けつ in 結果, 結局 and 結婚. Nothing here imports
aqt, so tests can run it on a scratch collection.
"""
import html
import re
from collections import defaultdict
from dataclasses import dataclass, field

from anki.collection import AddNoteRequest
from anki.consts import CARD_TYPE_NEW, CARD_TYPE_REV, QUEUE_TYPE_SUSPENDED

from . import sounds

TYPED = "kiku_typed"
NOTE_TYPES = ("Kiku", TYPED)  # the notes the words are in; a word's clip is from the last that has one
TYPED_DECK = "Type"  # problem words are judged here, subdecks included
FAMILY_DECK = "Type::Families"
TAG = "family"
MISSES = 5
KNOWN_WORDS = 3  # a sound with this many known words needs no card
NEW_A_DAY = 15
HINT_WORDS = 4  # on the front of a family card
BACK_WORDS = 10
CLIPS = 3  # words whose picture, sentence and audio a family card carries
LINE_WORDS = 3  # beside each kanji after a miss

_IMAGE = re.compile(r"<img\b[^>]*>")


@dataclass
class Word:
    text: str
    reading: str
    interval: int = 0  # the longest of its review cards, in days
    learned: bool = False  # one of its cards that isn't suspended is learned
    studied: bool = False
    typed: bool = False  # has a card in the typed decks
    misses: int = 0  # there
    suspended: bool = False  # there, after being studied
    parked: list = field(default_factory=list)  # those cards
    parts: list = field(default_factory=list)
    audio: str = ""  # the word said: its ExpressionAudio field
    clip: dict = None  # Picture, SentenceAudio, Sentence and SentenceFurigana of one of its notes

    @property
    def problem(self):
        return self.typed and (self.suspended or self.misses >= MISSES)

    @property
    def known(self):
        return not self.problem and self.learned

    def sounds(self):
        return [(part, sound) for part, _, sound in self.parts if sound]


def key(text, reading):
    return text.strip(), sounds.hiragana(re.sub(r"\s+", "", reading))


def _words(col, data):
    """The words of the notes, by key, with how well each is known: every
    word with a card in the typed decks, and every other word that has been
    studied."""
    typed_decks = set(col.decks.deck_and_child_ids(col.decks.id_for_name(TYPED_DECK)))
    in_typed_decks = ",".join(str(deck_id) for deck_id in typed_decks)
    learned_cards = learned(col)
    found = {}
    for name in NOTE_TYPES:
        notetype = col.models.by_name(name)
        at = {f["name"]: index for index, f in enumerate(notetype["flds"])}
        by_note = {}
        for note_id, fields, tags in col.db.all(
            "SELECT id, flds, tags FROM notes WHERE mid = ? AND id IN"
            f" (SELECT nid FROM cards WHERE type != {CARD_TYPE_NEW} OR did IN ({in_typed_decks}))",
            notetype["id"],
        ):
            if f" {TAG} " in tags:
                continue  # a family card is not a word
            values = fields.split("\x1f")
            word_key = key(values[at["Expression"]], values[at["ExpressionReading"]])
            word = by_note[note_id] = found.setdefault(word_key, Word(*word_key))
            word.audio = values[at["ExpressionAudio"]].strip() or word.audio
            picture = _IMAGE.search(values[at["Picture"]])
            audio = values[at["SentenceAudio"]].strip()
            # A note that already holds several clips (Kiku's groups) isn't taken apart.
            if picture and audio and "data-group-id" not in values[at["Picture"]] + audio:
                sentence = values[at["Sentence"]]
                word.clip = {
                    "Picture": picture.group(),
                    "SentenceAudio": audio,
                    "Sentence": sentence,
                    "SentenceFurigana": values[at["SentenceFurigana"]] or sentence,
                }
        misses = {}
        if name == TYPED:
            misses = dict(
                col.db.all(
                    "SELECT r.cid, count() FROM revlog r JOIN cards c ON c.id = r.cid JOIN notes n ON n.id = c.nid"
                    " WHERE n.mid = ? AND r.ease = 1 GROUP BY r.cid",
                    notetype["id"],
                )
            )
        for note_id, card_id, deck_id, card_type, queue, interval in col.db.all(
            "SELECT c.nid, c.id, c.did, c.type, c.queue, c.ivl FROM cards c JOIN notes n ON n.id = c.nid WHERE n.mid = ?",
            notetype["id"],
        ):
            word = by_note.get(note_id)
            if word is None:
                continue
            if card_type != CARD_TYPE_NEW:
                word.studied = True
                if queue != QUEUE_TYPE_SUSPENDED and card_id in learned_cards:
                    word.learned = True
            if card_type == CARD_TYPE_REV and queue != QUEUE_TYPE_SUSPENDED:
                word.interval = max(word.interval, interval)
            if deck_id in typed_decks:
                word.typed = True
                word.misses += misses.get(card_id, 0)
                # A suspended card that was never studied isn't parked: nobody gave up on it.
                if queue == QUEUE_TYPE_SUSPENDED and card_type != CARD_TYPE_NEW:
                    word.suspended = True
                    word.parked.append(card_id)
    parts = sounds.load(data, {text for text, _ in found})
    for word_key, word in found.items():
        word.parts = parts.get(word_key, [])
    return found


def _holds(longer, shorter):
    """Whether one word is the other with more around it: 普段から holds 普段.
    A single kanji is a word of its own, so 全部 doesn't hold 全."""
    return len(shorter) > 1 and shorter != longer and shorter in longer


def _apart(words):
    """The words in order, each text once, without those that hold another of them."""
    texts = {word.text for word in words}
    kept = {}
    for word in words:
        if not any(_holds(word.text, text) for text in texts):
            kept.setdefault(word.text, word)
    return list(kept.values())


def _clips(words):
    """The fields that give a card the clips of these words, the first shown
    first. Kiku shows one group at a time, the highest number first, and
    pages through the rest."""
    numbered = list(zip(range(len(words), 0, -1), words))

    def spans(text):
        return "".join(f'<span data-group-id="{group}">{text(word)}</span>' for group, word in numbered)

    return {
        "ExpressionAudio": "".join(word.audio for word in words),
        "Picture": "".join(
            word.clip["Picture"].replace("<img", f'<img data-group-id="{group}"', 1) for group, word in numbered
        ),
        "SentenceAudio": spans(lambda word: word.clip["SentenceAudio"]),
        "Sentence": spans(lambda word: word.clip["Sentence"]),
        "SentenceFurigana": spans(lambda word: word.clip["SentenceFurigana"]),
        "MiscInfo": spans(lambda word: f"{html.escape(word.text)} {html.escape(word.reading)}"),
    }


class Families:
    def __init__(self, col, data):
        self.words = _words(col, data)
        self.members = defaultdict(list)  # (kanji, sound) → its studied words, best known first
        for word in self.words.values():
            if word.studied:
                for pair in set(word.sounds()):
                    self.members[pair].append(word)
        for members in self.members.values():
            members.sort(key=lambda word: (word.problem, -word.interval, word.text))

    def learned(self):
        """How many of the words are learned."""
        return sum(word.learned for word in self.words.values())

    def line(self, text, reading):
        """For a word: each of its kanji, its sound there, and other words that
        share both. Nothing when that would only repeat the word's reading."""
        word = self.words.get(key(text, reading))
        if word is None:
            return []
        rows = []
        for kanji, sound in word.sounds():
            others = [
                other
                for other in self.members.get((kanji, sound), [])
                if other.text != word.text and not _holds(other.text, word.text) and not _holds(word.text, other.text)
            ]
            rows.append((kanji, sound, [other.text for other in _apart(others)[:LINE_WORDS]]))
        return rows if len(rows) > 1 or any(others for _, _, others in rows) else []

    def cards(self):
        """The fields of each family card to have, worst family first.

        A family gets a card when a problem word has it, at least two words
        share it, and it isn't known already: fewer than KNOWN_WORDS known
        words have it, and no typed word is the kanji on its own.
        """
        missed = defaultdict(int)
        for word in self.words.values():
            if word.problem:
                for pair in set(word.sounds()):
                    missed[pair] += word.misses
        out = []
        for (kanji, sound), _ in sorted(missed.items(), key=lambda item: (-item[1], item[0])):
            members = self.members[kanji, sound]
            apart = _apart(members)
            if len(apart) < 2 or sum(word.known for word in apart) >= KNOWN_WORDS:
                continue
            if any(word.typed and word.text == kanji for word in members):
                continue
            # The back has every problem word, worst first, then the rest.
            problems = sorted((word for word in members if word.problem), key=lambda word: -word.misses)
            back = list({word.text: word for word in problems + apart}.values())
            out.append(
                {
                    "Expression": kanji,
                    "ExpressionReading": sound,
                    "AcceptedReadings": sound,
                    "ExpressionFurigana": f"{kanji}[{sound}]",
                    "Hint": " · ".join(html.escape(word.text) for word in apart[:HINT_WORDS]),
                    "MainDefinition": "<br>".join(
                        f"{html.escape(word.text)} {html.escape(word.reading)}" for word in back[:BACK_WORDS]
                    ),
                    **_clips([word for word in back if word.clip][:CLIPS]),
                }
            )
        return out


def _family_notes(col):
    notes = {}
    for note_id in col.find_notes(f'"note:{TYPED}" "tag:{TAG}"'):
        note = col.get_note(note_id)
        notes[note["Expression"], note["ExpressionReading"]] = note
    return notes


def add_cards(col, known):
    """Puts the family cards in FAMILY_DECK: adds the missing ones and brings
    the others up to date. Returns how many were added and how many changed."""
    deck_id = col.decks.id_for_name(FAMILY_DECK)
    if deck_id is None:
        deck = col.decks.new_deck()
        deck.name = FAMILY_DECK
        # The typed decks' preset gives no new cards a day: each deck sets its own limit.
        deck.normal.config_id = col.decks.get(col.decks.id_for_name(TYPED_DECK))["conf"]
        deck.normal.new_limit = NEW_A_DAY
        deck_id = col.decks.add_deck(deck).id

    existing = _family_notes(col)
    notetype = col.models.by_name(TYPED)
    # Adding a note makes its deck the one Anki's Add window offers for the
    # note type next time. That is put back afterwards.
    offered = col.get_aux_notetype_config(notetype["id"], "lastDeck")
    new, stale = [], []
    for fields in known.cards():
        note = existing.get((fields["Expression"], fields["ExpressionReading"]))
        if note is None:
            note = col.new_note(notetype)
            new.append(AddNoteRequest(note, deck_id))
        elif note.tags == [TAG] and all(note[name] == value for name, value in fields.items()):
            continue
        else:
            stale.append(note)
        # Only the family's own tag: Telly tags a new note that it takes for a mined card.
        note.tags = [TAG]
        for name, value in fields.items():
            note[name] = value
    # The notes go in together: Anki keeps only its last 30 steps to undo, so
    # one step for each note would push the caller's own step out.
    if new:
        col.add_notes(new)
        if offered is not None:
            col.set_aux_notetype_config(notetype["id"], "lastDeck", offered, undoable=True)
    if stale:
        col.update_notes(stale)
    return len(new), len(stale)


def put_away(col):
    """Suspends the family cards that aren't suspended yet, and returns how many."""
    cards = col.find_cards(f'"note:{TYPED}" "tag:{TAG}" -is:suspended')
    if cards:
        col.sched.suspend_cards(cards)
    return len(cards)


def learned(col, card_id=None):
    """The cards whose answer is known: right on the first try of each of
    the last two days they came up, or right at first sight on their only
    day. Of every card, or of one."""
    # In SQLite: sending every review to Python took 4.5 s on 312,000 of them
    # and this takes 0.5 s.
    # The inner query is the first rating of each day (the ease beside
    # min(id)); the one around it numbers a card's days from the newest. It
    # has to start with SELECT: Anki takes anything else for a change to the
    # collection and forgets what there is to undo.
    return set(
        col.db.list(
            f"""SELECT cid FROM (
                    SELECT cid, ease, row_number() OVER (PARTITION BY cid ORDER BY ago) AS nth,
                           count() OVER (PARTITION BY cid) AS days
                    FROM (
                        SELECT cid, (? - id / 1000) / 86400 AS ago, ease, min(id) FROM revlog
                        WHERE ease > 0 {"AND cid = ?" if card_id else ""} GROUP BY cid, ago
                    )
                ) WHERE nth <= 2 GROUP BY cid
                HAVING min(ease) >= CASE WHEN max(days) = 1 THEN 3 ELSE 2 END""",
            col.sched.day_cutoff,
            *([card_id] if card_id else []),
        )
    )


def _learned(col, card_id):
    return card_id in learned(col, card_id)


def bring_back(col, known, count, family_cards=True):
    """Unsuspends up to count parked cards in the typed decks and returns
    what is on them.

    Family cards come first, since their words wait for them. A word is ready
    when the card of each of its sounds that has one is learned. Words with
    such a card come before words without, and the least missed first.

    Without family_cards the family cards stay parked and no word waits for
    one.
    """
    family = _family_notes(col) if family_cards else {}
    ready = []
    for (kanji, _), note in family.items():
        parked = [card.id for card in note.cards() if card.queue == QUEUE_TYPE_SUSPENDED]
        if parked:
            ready.append((0, 0, kanji, parked))
    learned = {}
    for word in known.words.values():
        if not word.parked:
            continue
        needed = [family[pair] for pair in set(word.sounds()) if pair in family]
        for note in needed:
            if note.id not in learned:
                learned[note.id] = all(_learned(col, card.id) for card in note.cards())
        if all(learned[note.id] for note in needed):
            ready.append((1 if needed else 2, word.misses, word.text, word.parked))
    chosen = sorted(ready)[:count]
    if chosen:
        col.sched.unsuspend_cards([card for *_, cards in chosen for card in cards])
    return [text for _, _, text, _ in chosen]
