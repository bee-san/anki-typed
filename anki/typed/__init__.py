"""Typed, the Anki add-on.

For the kiku_typed cards of the Type decks:

- keeps what was typed for every answer given in Anki's reviewer, and where
  every card stands each day (log.py);
- shows the cards of the untyped decks without their type box;
- after a miss, shows each kanji of the word with its sound and other words
  that share both, and asks for the reading to be typed before the card can
  be rated;
- rates cards from a game controller (controller.py);
- buries a card for the day once it has had its misses (misses.py);
- once a day, makes a typed card for each kanji sound that the problem words
  share, and brings a few parked words back (families.py);
- shows how many words are known under the deck list.
"""
import html
import re
import time
from pathlib import Path

from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.operations.collection import undo
from aqt.operations.deck import set_current_deck
from aqt.qt import QTimer
from aqt.utils import tooltip

from . import controller, families, log, misses

FOLDER = Path(__file__).parent
DATABASE = FOLDER / "user_files" / "typed_answers.db"
DAY = FOLDER / "user_files" / "day.txt"  # Anki's number for the day the daily step last ran
FURIGANA = FOLDER / "furigana.txt.gz"
BACK_A_DAY = 5
EASES = {"again": 1, "hard": 2, "good": 3, "easy": 4}
STEPS = {"up": -1, "down": 1}
PAD_STATES = ("deckBrowser", "overview", "review")

# Goes under the card's own check of the answer when that check says the
# answer was wrong or missing. .kt-check, .tmw-verdict, .tmw-main, .tmw-alt
# and the romaji converter (__tmwKana) are the kiku_typed template's; the box
# is drawn like the template's own.
AFTER = """
<div id="typed-after" hidden>
<div id="typed-family">{rows}</div>
<input id="typed-again" aria-label="Reading" placeholder="Type the reading" autocomplete="off" autocapitalize="off" spellcheck="false">
</div>
<style>
#typed-family { margin-top: 14px; font-size: 17px; line-height: 1.9; }
#typed-family .typed-kanji { margin-right: 2px; font-family: var(--font-secondary, serif); font-size: 24px; }
#typed-family .typed-others { margin-left: 8px; opacity: .7; }
#typed-again { display: block; width: min(90%, 20rem); margin: 14px auto 0; padding: 9px 12px; border: 1px solid rgba(200, 30, 100, .35); border-radius: 8px; font-size: 22px; text-align: center; color: #242523; background: rgba(255, 255, 255, .75); }
#typed-again:focus { border-color: rgba(200, 30, 100, .8); }
#typed-again[readonly] { border-color: #2e8b57; color: #27754d; }
</style>
<script>
(function () {
  var after = document.getElementById("typed-after");
  var check = document.querySelector(".kt-check");
  var verdict = document.querySelector(".tmw-verdict");
  if (!check || !verdict || verdict.classList.contains("good")) return;
  check.appendChild(after);
  after.hidden = false;

  // The readings as the card shows them: typing any one of them is right.
  var plain = function (text) {
    text = text.replace(/[\\s\\u3000]+/g, "");
    if (window.__tmwKana) text = window.__tmwKana(text, true);
    return text.replace(/[\\u30a1-\\u30f6]/g, function (c) { return String.fromCharCode(c.charCodeAt(0) - 0x60); });
  };
  var shown = [];
  var main = check.querySelector(".tmw-main");
  if (main) shown.push(plain(main.textContent));
  check.querySelectorAll(".tmw-alt").forEach(function (alt) {
    if (alt.firstChild) shown.push(plain(alt.firstChild.textContent));
  });
  shown = shown.filter(Boolean);
  var again = document.getElementById("typed-again");
  if (!shown.length) { again.hidden = true; return; }

  pycmd("typed:retype");
  // Keep Anki's and Kiku's keys from acting while the reading is typed.
  ["keydown", "keyup", "keypress"].forEach(function (type) {
    again.addEventListener(type, function (event) { event.stopPropagation(); });
  });
  again.addEventListener("input", function (event) {
    if (!event.isComposing && window.__tmwKana && again.selectionStart === again.value.length) {
      var kana = window.__tmwKana(again.value, false);
      if (kana !== again.value) again.value = kana;
    }
    if (shown.indexOf(plain(again.value)) < 0) return;
    again.value = "\\u2713 " + plain(again.value);
    again.readOnly = true;
    again.blur();
    pycmd("typed:retyped");
  });
  // Kiku draws the rest of the card a moment later and takes the focus with
  // it, so the box takes it back for the first second and a half.
  var until = Date.now() + 1500;
  var hold = setInterval(function () {
    if (Date.now() > until || again.readOnly) return clearInterval(hold);
    if (document.activeElement !== again) again.focus();
  }, 50);
})();
</script>
"""

# For a card in an untyped deck: no type box on the front, and on the back
# the readings without the check of what was typed or the romaji to type.
UNTYPED = "<style>.kt-type, .tmw-romaji, .tmw-alt-romaji { display: none !important; }</style>"

known = None  # the families, read in the background
known_on = None  # Anki's number for the day they were read
reading = False
retyping = None  # the card whose reading has to be typed before it can be rated
answering = None  # the card being answered, and its newest review before the answer
asked = None  # when the question showed, on time.monotonic()
revealed = None  # when its answer showed
pad = QTimer(mw)  # looks at the controller while the deck list, an overview or the reviewer shows
pad.setInterval(20)
held = 0  # the controller's buttons at the last look


def untyped(card):
    """Whether the card's deck shows its cards without the type box."""
    return mw.col.decks.name(card.odid or card.did) in mw.addonManager.getConfig(__name__)["untyped_decks"]


def answered(reviewer, card, ease):
    # Anki says so once the answer is saved, with the card the reviewer has by
    # then. That can be another card, and an undo can take the answer back
    # first, so the card comes from before_answer and its review has to be new.
    card, before = answering
    note = card.note()
    if note.note_type()["name"] != log.NOTE_TYPE or log.last(mw.col, card.id) == before:
        return
    box = not untyped(card)
    misses_a_day = mw.addonManager.getConfig(__name__)["misses_a_day"]
    buried = ease == 1 and misses.limit(mw.col, card, misses_a_day)
    front = None if asked is None or revealed is None else round((revealed - asked) * 1000)
    log.add(DATABASE, mw.col, card, note, reviewer.typedAnswer if box else None, box, front, buried)
    if buried:
        tooltip(f"Missed {misses_a_day} times today. Back tomorrow.")


def shown(text, card, kind):
    if kind not in ("reviewQuestion", "reviewAnswer"):
        return text
    note = card.note()
    if note.note_type()["name"] != log.NOTE_TYPE:
        return text
    if untyped(card):
        return text + UNTYPED
    if kind == "reviewQuestion":
        return text
    rows = []
    if known is not None and not note.has_tag(families.TAG):
        rows = known.line(note["Expression"], note["ExpressionReading"])
    written = "".join(
        f'<div><span class="typed-kanji">{html.escape(kanji)}</span> {html.escape(sound)}'
        + (f' <span class="typed-others">{html.escape(" · ".join(others))}</span>' if others else "")
        + "</div>"
        for kanji, sound, others in rows
    )
    return text + AFTER.replace("{rows}", written)


def autoplay(tags, side, context):
    """A family card has the clips of several words. On its answer the words
    are said and the first clip plays; the others are a click away in Kiku."""
    if side != "answer" or context is not mw.reviewer or mw.reviewer.card is None:
        return
    note = mw.reviewer.card.note()
    if note.note_type()["name"] != log.NOTE_TYPE or not note.has_tag(families.TAG):
        return
    later = re.findall(r"\[sound:([^\]]+)\]", note["SentenceAudio"])[1:]
    # tags is the card's own list, which Anki also reads when a play button
    # is clicked, so the card keeps a whole copy.
    mw.reviewer.card.render_output().answer_av_tags = list(tags)
    tags[:] =[tag for tag in tags if getattr(tag, "filename", None) not in later]


def message(handled, text, context):
    global retyping
    if text == "typed:retype":
        retyping = mw.reviewer.card.id if mw.reviewer.card else None
        return (True, None)
    if text == "typed:retyped":
        retyping = None
        return (True, None)
    return handled


def before_answer(ease_tuple, reviewer, card):
    global answering
    if retyping != card.id:
        answering = (card, log.last(mw.col, card.id))
        return ease_tuple
    tooltip("Type the reading first")
    reviewer.web.eval('document.getElementById("typed-again").focus();')
    return (False, ease_tuple[1])


def question(card):
    global retyping, asked, revealed
    retyping = None
    asked, revealed = time.monotonic(), None


def answer(card):
    global revealed
    revealed = time.monotonic()


def start_day():
    """Reads the families and, the first time each day, adds the family cards
    that are missing (or suspends them all, when family cards are off) and
    brings parked words back."""
    global reading
    if reading:
        return
    reading = True

    def read(families_read):
        global known, known_on, reading
        known, known_on, reading = families_read, mw.col.sched.today, False
        if mw.state == "deckBrowser":
            mw.deckBrowser.refresh()  # for the words known
        if not DAY.exists() or DAY.read_text() != str(known_on):
            daily(families_read, known_on)

    def failed(error):
        global reading
        reading = False
        raise error

    QueryOp(parent=mw, op=lambda col: families.Families(col, FURIGANA), success=read).failure(failed).run_in_background()


def daily(families_read, day):
    done = {}
    config = mw.addonManager.getConfig(__name__)

    def step(col):
        undo = col.add_custom_undo_entry("Typed’s daily step")
        if config["family_cards"]:
            done["added"], _ = families.add_cards(col, families_read)
        else:
            done["away"] = families.put_away(col)
        done["back"] = families.bring_back(col, families_read, BACK_A_DAY, config["family_cards"])
        log.day(DATABASE, col, config)
        return col.merge_undo_entries(undo)

    def finished(_changes):
        DAY.parent.mkdir(exist_ok=True)
        DAY.write_text(str(day))
        said = []
        for count, what in ((done.get("added"), "added"), (done.get("away"), "suspended")):
            if count:
                said.append(f"{count} family {'card' if count == 1 else 'cards'} {what}")
        if done["back"]:
            said.append("Back today: " + html.escape(" · ".join(done["back"])))
        if said:
            tooltip("<br>".join(said), period=6000)

    CollectionOp(parent=mw, op=step).success(finished).run_in_background()


def look():
    """Does what the controller's buttons that have just gone down are set to.
    Only while Anki's window is the active one: Windows gives the buttons
    wherever the controller is used, and a game would rate cards."""
    global held
    before, held = held, controller.held()
    down = controller.pressed(before, held)
    if not down or not mw.isActiveWindow():
        return
    if mw.state == "review" and mw.reviewer.state == "transition":
        # An answer is being saved, and Anki says it was answered only once
        # that's done, for whatever card the reviewer then has. An undo
        # pressed now takes the answer back first, so it is logged as an
        # older review, and leaving now leaves the reviewer with no card.
        return
    buttons = mw.addonManager.getConfig(__name__)["controller"]
    for name in down:
        action = buttons.get(name)
        if action == "decks":
            mw.moveToState("deckBrowser")
        elif mw.state == "review":
            review(action)
        elif action == "good":
            # The deck list's highlighted deck is Anki's current one, as an overview's is.
            mw.col.startTimebox()
            mw.moveToState("review")
        elif action in STEPS and mw.state == "deckBrowser":
            shown = list(controller.rows(mw.deckBrowser._render_data.tree))
            # As a click with Shift held: the deck is highlighted, not opened.
            set_current_deck(
                parent=mw, deck_id=controller.step(shown, mw.col.decks.get_current_id(), STEPS[action])
            ).run_in_background()


def review(action):
    if action == "good" and mw.reviewer.state == "question":
        mw.reviewer.onEnterKey()
    elif action in EASES:
        mw.reviewer._answerCard(EASES[action])  # does nothing until the answer shows
    elif action == "undo":
        undo(parent=mw)
    elif action == "replay":
        mw.reviewer.replayAudio()


def state_changed(new_state, old_state):
    if new_state in PAD_STATES:
        pad.start()
    else:
        pad.stop()
    # Every time, not once a day: the answers given since change which words are known.
    if new_state == "deckBrowser" and mw.col is not None:
        start_day()


def deck_list(deck_browser, content):
    """Under the deck list: how many words are known."""
    if known is not None:
        count = known.learned()
        content.stats += f"<div>{count:,} {'word' if count == 1 else 'words'} known</div>"


gui_hooks.deck_browser_will_render_content.append(deck_list)
gui_hooks.reviewer_did_answer_card.append(answered)
gui_hooks.card_will_show.append(shown)
gui_hooks.av_player_will_play_tags.append(autoplay)
gui_hooks.webview_did_receive_js_message.append(message)
gui_hooks.reviewer_will_answer_card.append(before_answer)
gui_hooks.reviewer_did_show_question.append(question)
gui_hooks.reviewer_did_show_answer.append(answer)
gui_hooks.profile_did_open.append(start_day)
gui_hooks.state_did_change.append(state_changed)
pad.timeout.connect(look)
