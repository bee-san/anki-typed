"""Typed, the Anki add-on.

Anki's review log keeps the rating and the time of an answer, but not what was
typed. This keeps the typed text of every kiku_typed card answered in Anki's
reviewer, in user_files/typed_answers.db; see log.py for the table.
"""
from pathlib import Path

from aqt import gui_hooks, mw

from . import log

DATABASE = Path(__file__).parent / "user_files" / "typed_answers.db"


def keep(reviewer, card, ease):
    note = card.note()
    if note.note_type()["name"] == log.NOTE_TYPE:
        log.add(DATABASE, mw.col, card, note, reviewer.typedAnswer)


gui_hooks.reviewer_did_answer_card.append(keep)
