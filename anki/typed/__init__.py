"""Typed, the Anki add-on.

For the kiku_typed cards of the Type decks:

- keeps what was typed for every answer given in Anki's reviewer (log.py);
- after a miss, shows each kanji of the word with its sound and other words
  that share both (families.py);
- Tools → Add family cards makes a typed card for each kanji sound that the
  problem words share (families.py).
"""
import html
from pathlib import Path

from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import QAction, qconnect
from aqt.utils import tooltip

from . import families, log

FOLDER = Path(__file__).parent
DATABASE = FOLDER / "user_files" / "typed_answers.db"
FURIGANA = FOLDER / "furigana.txt.gz"

# Goes under the card's own check of the answer when that check says the
# answer was wrong or missing. .kt-check and .tmw-verdict are the kiku_typed
# template's.
FAMILY = """
<div id="typed-family" hidden>{rows}</div>
<style>
#typed-family { margin-top: 14px; font-size: 17px; line-height: 1.9; }
#typed-family .typed-kanji { margin-right: 2px; font-family: var(--font-secondary, serif); font-size: 24px; }
#typed-family .typed-others { margin-left: 8px; opacity: .7; }
</style>
<script>
(function () {
  var family = document.getElementById("typed-family");
  var check = document.querySelector(".kt-check");
  var verdict = document.querySelector(".tmw-verdict");
  if (!check || !verdict || verdict.classList.contains("good")) return;
  check.appendChild(family);
  family.hidden = false;
})();
</script>
"""

known = None  # the families, read in the background each time a profile opens


def keep(reviewer, card, ease):
    note = card.note()
    if note.note_type()["name"] == log.NOTE_TYPE:
        log.add(DATABASE, mw.col, card, note, reviewer.typedAnswer)


def read_families():
    global known
    known = None

    def remember(read):
        global known
        known = read

    QueryOp(parent=mw, op=lambda col: families.Families(col, FURIGANA), success=remember).run_in_background()


def show_family(text, card, kind):
    if kind != "reviewAnswer" or known is None:
        return text
    note = card.note()
    if note.note_type()["name"] != families.TYPED or note.has_tag(families.TAG):
        return text
    rows = known.line(note["Expression"], note["ExpressionReading"])
    if not rows:
        return text
    written = "".join(
        f'<div><span class="typed-kanji">{html.escape(kanji)}</span> {html.escape(sound)}'
        + (f' <span class="typed-others">{html.escape(" · ".join(others))}</span>' if others else "")
        + "</div>"
        for kanji, sound, others in rows
    )
    return text + FAMILY.replace("{rows}", written)


def add_family_cards():
    counts = []

    def add(col):
        undo = col.add_custom_undo_entry("Add family cards")
        counts.extend(families.add_cards(col, FURIGANA))
        return col.merge_undo_entries(undo)

    def done(_changes):
        added, changed = counts
        said = []
        if added:
            said.append(f"{added} family {'card' if added == 1 else 'cards'} added")
        if changed:
            said.append(f"{changed} family {'card' if changed == 1 else 'cards'} updated")
        tooltip("<br>".join(said) or "No new family cards")

    CollectionOp(parent=mw, op=add).success(done).run_in_background()


gui_hooks.reviewer_did_answer_card.append(keep)
gui_hooks.profile_did_open.append(read_families)
gui_hooks.card_will_show.append(show_family)

action = QAction("Add family cards", mw)
qconnect(action.triggered, add_family_cards)
mw.form.menuTools.addAction(action)
