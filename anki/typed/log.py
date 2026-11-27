"""The log of answers to kiku_typed cards.

answers has one row for each answer, keyed by the review it made in Anki's own
review log (revlog.id), so the two can be read together. The rating and the
time are copied from that review. cards and days have where every card stood
and the add-on's settings, once a day. Nothing here imports aqt, so tests can
run it on a scratch collection.
"""
import contextlib
import json
import sqlite3
from pathlib import Path

NOTE_TYPE = "kiku_typed"

_ANSWERS = """
CREATE TABLE IF NOT EXISTS answers (
    review INTEGER PRIMARY KEY,  -- revlog.id: when the answer was given, in ms
    card INTEGER NOT NULL,
    note INTEGER NOT NULL,
    expression TEXT NOT NULL,
    expected TEXT NOT NULL,      -- the ExpressionReading field
    accepted TEXT NOT NULL,      -- the AcceptedReadings field
    typed TEXT,                  -- what the card read from the box; NULL when the box was never read
    ease INTEGER NOT NULL,       -- 1 Again, 2 Hard, 3 Good, 4 Easy
    taken INTEGER NOT NULL       -- ms
)
"""

# Columns of answers that came later. A log from before them gains them here,
# empty for the rows it already has.
_LATER = {
    "box": "INTEGER",  # 1 when the card had its type box, 0 in an untyped deck
    "deck": "TEXT",  # the card's deck
    "front": "INTEGER",  # ms from the question showing to the answer showing
    "buried": "INTEGER",  # 1 when this miss was the day's last and buried the card
}

_CARDS = """
CREATE TABLE IF NOT EXISTS cards (
    day INTEGER NOT NULL,     -- Anki's number for the day
    card INTEGER NOT NULL,
    deck TEXT NOT NULL,
    queue INTEGER NOT NULL,   -- -1 suspended, -2 and -3 buried, 0 new, 1 and 3 learning, 2 review
    type INTEGER NOT NULL,    -- 0 new, 1 learning, 2 review, 3 relearning
    due INTEGER NOT NULL,
    ivl INTEGER NOT NULL,
    reps INTEGER NOT NULL,
    lapses INTEGER NOT NULL,
    data TEXT NOT NULL,       -- Anki's own JSON, with the memory state Anki stores
    PRIMARY KEY (day, card)
)
"""

_DAYS = """
CREATE TABLE IF NOT EXISTS days (
    day INTEGER PRIMARY KEY,  -- Anki's number for the day
    config TEXT NOT NULL      -- the add-on's settings that day, as JSON
)
"""


@contextlib.contextmanager
def _open(database):
    Path(database).parent.mkdir(exist_ok=True)
    connection = sqlite3.connect(database)
    try:
        with connection:
            connection.execute(_ANSWERS)
            connection.execute(_CARDS)
            connection.execute(_DAYS)
            have = {row[1] for row in connection.execute("PRAGMA table_info(answers)")}
            for name, kind in _LATER.items():
                if name not in have:
                    connection.execute(f"ALTER TABLE answers ADD COLUMN {name} {kind}")
            yield connection
    finally:
        connection.close()


def last(col, card_id):
    """The card's newest review in Anki's log, or 0 when it has none."""
    return col.db.scalar("SELECT max(id) FROM revlog WHERE cid = ?", card_id) or 0


def add(database, col, card, note, typed, box=True, front=None, buried=False):
    """Keeps the answer just given to card. Call it once Anki has saved the review."""
    review, ease, taken = col.db.first(
        "SELECT id, ease, time FROM revlog WHERE cid = ? ORDER BY id DESC LIMIT 1", card.id
    )
    with _open(database) as connection:
        connection.execute(
            "INSERT INTO answers (review, card, note, expression, expected, accepted, typed, ease, taken,"
            " box, deck, front, buried) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                review,
                card.id,
                card.nid,
                note["Expression"],
                note["ExpressionReading"],
                note["AcceptedReadings"],
                typed,
                ease,
                taken,
                int(box),
                col.decks.name(card.odid or card.did),
                front,
                int(buried),
            ),
        )


def day(database, col, config):
    """Keeps where every kiku_typed card stands today, and the add-on's settings.
    The review log has every answer but not a card being parked, buried or
    made new again, so this is what shows those later."""
    today = col.sched.today
    cards = [
        (today, card, col.decks.name(deck), *rest)
        for card, deck, *rest in col.db.all(
            "SELECT c.id, CASE WHEN c.odid THEN c.odid ELSE c.did END, c.queue, c.type, c.due, c.ivl,"
            " c.reps, c.lapses, c.data FROM cards c JOIN notes n ON n.id = c.nid"
            " JOIN notetypes t ON t.id = n.mid WHERE t.name = ?",
            NOTE_TYPE,
        )
    ]
    with _open(database) as connection:
        connection.executemany("INSERT OR REPLACE INTO cards VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", cards)
        connection.execute(
            "INSERT OR REPLACE INTO days VALUES (?, ?)", (today, json.dumps(config, ensure_ascii=False))
        )
