"""Misses in a day.

A card missed MISSES_A_DAY times in one day is buried until the next: once a
card has been missed twice, more tries the same day mostly miss again and
don't show the next morning. Nothing here imports aqt, so tests can run it on
a scratch collection.
"""

MISSES_A_DAY = 2


def today(col, card_id):
    """How many times the card has been answered Again since Anki's day began."""
    began = (col.sched.day_cutoff - 86400) * 1000
    return col.db.scalar("SELECT count() FROM revlog WHERE cid = ? AND ease = 1 AND id >= ?", card_id, began)


def limit(col, card):
    """Buries the card until tomorrow when it has had its misses for today,
    and says whether it did. Call it once Anki has saved an Again: the burying
    joins that answer's step, so one Undo takes both back."""
    if today(col, card.id) < MISSES_A_DAY:
        return False
    answer = col.undo_status().last_step
    col.sched.bury_cards([card.id])
    col.merge_undo_entries(answer)
    return True
