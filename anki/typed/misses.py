"""Misses in a day.

A card missed a set number of times in one day (misses_a_day in the add-on's
config) is buried until the next: after a few misses, more tries the same day
mostly miss again and don't show the next morning. Nothing here imports aqt,
so tests can run it on a scratch collection.
"""


def today(col, card_id):
    """How many times the card has been answered Again since Anki's day began."""
    began = (col.sched.day_cutoff - 86400) * 1000
    return col.db.scalar("SELECT count() FROM revlog WHERE cid = ? AND ease = 1 AND id >= ?", card_id, began)


def limit(col, card, misses_a_day):
    """Buries the card until tomorrow when it has had its misses for today,
    and says whether it did. Call it once Anki has saved an Again: the burying
    joins that answer's step, so one Undo takes both back."""
    if today(col, card.id) < misses_a_day:
        return False
    answer = col.undo_status().last_step
    col.sched.bury_cards([card.id])
    col.merge_undo_entries(answer)
    return True
