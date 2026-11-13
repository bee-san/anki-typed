"""The log of typed answers.

One row for each answer, keyed by the review it made in Anki's own review log
(revlog.id), so the two can be read together. The rating and the time are
copied from that review. Nothing here imports aqt, so tests can run it on a
scratch collection.
"""
import sqlite3
from pathlib import Path

NOTE_TYPE = "kiku_typed"

_TABLE = """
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


def add(database, col, card, note, typed):
    """Keeps the answer just given to card. Call it once Anki has saved the review."""
    review, ease, taken = col.db.first(
        "SELECT id, ease, time FROM revlog WHERE cid = ? ORDER BY id DESC LIMIT 1", card.id
    )
    Path(database).parent.mkdir(exist_ok=True)
    connection = sqlite3.connect(database)
    try:
        with connection:
            connection.execute(_TABLE)
            connection.execute(
                "INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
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
                ),
            )
    finally:
        connection.close()
