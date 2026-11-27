# Typed

An Anki add-on for the `kiku_typed` cards of the Type decks. It does eight things:

- **Keeps what you type.** Anki's review log keeps the rating and the time of each answer, but drops the text.
- **Makes a miss count.** Under the card's check: each kanji of the word, its sound, and other words that share both. Then you type the reading before the card can be rated.
- **Stops at four misses a day.** A card's fourth miss buries it until tomorrow.
- **Makes family cards.** A typed card for each kanji sound that problem words share: 結 → けつ, for 結果, 結局 and 結婚. Off as installed.
- **Brings parked words back.** A few suspended words return each day.
- **Shows chosen decks untyped.** Their cards lose the type box and are rated by hand.
- **Takes a game controller.** Its buttons pick a deck, show the answer and rate the card.
- **Counts the words you know.** Under the deck list, in place of Anki's mature cards.

Built for Anki 26.9. Nothing needs setting up: it works on its own once Anki is restarted.

## The log

A `kiku_typed` card has Anki's own type box. When a card is answered in Anki's reviewer, the add-on takes the text Anki read from the box, after the card has turned romaji into kana, and writes one row to `user_files\typed_answers.db` in the add-on's folder (`%APPDATA%\Anki2\addons21\typed`).

Each row is keyed by the review it made in Anki's review log, so the two can be read together:

| Column | What it holds |
| --- | --- |
| `review` | `revlog.id` of the answer: when it was given, in ms |
| `card`, `note` | Anki's ids |
| `expression` | the `Expression` field |
| `expected` | the `ExpressionReading` field |
| `accepted` | the `AcceptedReadings` field |
| `typed` | what the card read from the box: empty when nothing was typed, `NULL` when the box was never read |
| `ease` | 1 Again, 2 Hard, 3 Good, 4 Easy |
| `taken` | time on the card, in ms |
| `box` | 1 when the card had its type box, 0 in an untyped deck |
| `deck` | the card's deck |
| `front` | time from the question showing to the answer showing, in ms |
| `buried` | 1 when this miss was the day's last and buried the card |

The last four are empty for answers from before they were kept.

Details:

- **Only Anki's reviewer.** Answers given in WoW (Anki Circle), at Tidepool's block page or on a phone never reach the add-on. They have a review but no row.
- **The rating is yours.** The card shows whether the text matched. The row keeps what was typed and the rating you gave.
- **Undo** removes the review from Anki's log and leaves the row. Join on `revlog.id` to leave those out.

### Each day

The review log has every answer, but not a card being parked, buried or made new again. So the daily step also writes to the same file:

- `cards`: a row for each `kiku_typed` card each day, with its deck, `queue`, `type`, `due`, `ivl`, `reps`, `lapses` and `data` as Anki has them.
- `days`: the add-on's settings that day.

## Untyped decks

A deck named in `untyped_decks` shows its cards without the type box. The back shows the readings, without the check or the romaji. Nothing goes under the card after a miss, and the card is rated by hand. The misses limit still counts.

Each answer is still logged, with `box` 0 and `typed` empty.

Set it in Tools → Add-ons → Typed → Config. Give each deck its whole name, as in `Type::Student`. As installed it has `Type::Student`, `Type::Trainee` and `Type::Families`.

## Controller

A game controller works on Anki's deck list, on a deck's overview and in the reviewer, for any card. It has to be one Windows takes for an Xbox pad: an Xbox pad, an 8BitDo pad in its X-input mode, or the pad of a handheld.

| Button | What it does |
| --- | --- |
| Bottom face button | Starts the highlighted deck, shows the answer, then rates Good |
| Right face button | Again |
| Left face button | Hard |
| Top face button | Easy |
| Left bumper | Undo |
| Right bumper | Replay audio |
| D-pad up and down | Move the highlight on the deck list |
| Back | Goes to the deck list |

The face buttons go by where they sit, since Xbox and Nintendo pads print different letters on them.

Details:

- **Straight to the cards.** On the deck list the bottom button starts the highlighted deck without stopping at its overview. When a deck runs out, Anki shows its finished screen: Back goes to the deck list for the next one.
- **The rows that show.** The d-pad walks the deck list as it's drawn, so the decks inside a folded deck are passed over. Starting the folded deck studies them all.
- **Not while an answer is being saved.** A press between rating a card and the next card showing does nothing, as with Anki's own reviewer keys.
- **Only while Anki's window is the active one.** A game played with Anki open doesn't rate cards.
- **A typed card still needs its keys.** The bottom button shows the answer with whatever is in the box, and after a miss the reading has to be typed before a button rates the card.

To change what a button does, set `controller` in Tools → Add-ons → Typed → Config. The settings page lists the buttons and what they can do.

## After a miss

When the card's own check says the answer was wrong or missing, two things go under it.

![報告 answered wrongly: under the reading, 報 ほう with 情報, 告 こく with 告白 and 忠告, then a box that says “Type the reading”](docs/after-a-miss.png)

**The family.** A line for each kanji: the kanji, its sound, and up to three other words that share both, the best known first. A word with one kanji and no other word to show gets no line.

**The reading, typed.** A box asks for the reading. Romaji turns into kana as it does on the front, and any reading the card shows is right. Until it's typed the card can't be rated: Anki says “Type the reading first” and puts the cursor back in the box.

Nothing is added after a right answer.

## Four misses a day

When a card is rated Again for the fourth time in Anki's day, it's buried until tomorrow, and Anki says so. The burying joins the answer, so one Undo takes both back. Misses from anywhere count, but only an answer in Anki's reviewer buries.

To change the number, set `misses_a_day` in Tools → Add-ons → Typed → Config.

## Families

A **family** is a kanji with one of its sounds, and the words you've studied that have it. The words come from the `Kiku` and `kiku_typed` notes. The sound is the plain one: けつ for 結 in both 結論 and 結果 (けっか), かい for 会 in both 会社 and 株式会社 (かぶしきがいしゃ).

A **problem word** has a studied card in the Type decks that is suspended, or has been missed five times or more.

The families are read in the background when Anki opens the profile, and again the first time the deck list shows on a new day.

## Words known

Under the deck list: “674 words known”. A word is learned when one of its cards that isn't suspended was:

- right on the first try of each of the last two days it came up, or
- rated Good or Easy at first sight, if it has come up on one day only.

Hard counts as right. A word is a `Kiku` or `kiku_typed` note that isn't a family card, and two notes with the same word and reading are one word. The count is read again each time the deck list shows.

Anki's mature cards (an interval of 21 days or more) don't show this with the RWKV-Instant scheduler: the interval Anki stores is no longer what decides the next review, and it stays at a few days however well a word is known.

## The daily step

Once a day, right after the families are read, the add-on adds the family cards that are missing, brings the others up to date and brings parked words back. Anki says what it did. It is one step to undo, “Typed’s daily step”.

### Family cards

Family cards are off as installed. Over their first two weeks, hard words with a family card were learned no faster than hard words without one, and the cards took 39% of the time in the Type decks. While they are off, the daily step suspends every family card, adds none, and no parked word waits for one. To turn them on, set `family_cards` to `true` in Tools → Add-ons → Typed → Config. The rest of this section is how they work when on.

The cards are in `Type::Families`. A family gets a card when:

- a problem word has it,
- at least two words share it (普段から beside 普段 counts as one word),
- fewer than three known words have it, where a known word is a [learned](#words-known) word that isn't a problem word,
- no typed card is the kanji on its own.

The front shows the kanji and up to four of the family's words. You type the sound.

![The front of a family card: 報, with 報告 and 情報 under it, and the type box](docs/family-card.png)

The back lists up to ten of the words with their readings, problem words first. It also carries the clips of up to three of those words, problem words first: each one's picture, sentence and sentence audio, as Kiku's groups, so Kiku pages through them. `MiscInfo` says whose clip it is. When the answer shows, Anki says those words and plays the first clip; the other clips play from Kiku.

The deck is made with the Type deck's preset and 15 new cards a day. A family card keeps the tag `family` and no other. It has a picture and audio from the start, so Telly's card finisher doesn't take it for a card that was just mined.

### Parked words

A parked word is a studied card in the Type decks that is suspended. Up to five come back each day:

- Parked family cards first, since their words wait for them.
- Then words whose sounds are learned. Each sound of the word that has a family card must be right on the first try of the last two days it came up, or right at first sight.
- Then words with no family card to wait for.

Within each, the least missed come first. With family cards off, only the last kind applies: every parked word is ready, the least missed first.

## Install

```powershell
.\install.ps1
```

Then restart Anki.

## Tests

The tests need Python 3.13 (Anki's version) and Anki's own packages on the path:

```powershell
$env:PYTHONPATH = "$env:LOCALAPPDATA\Programs\Anki\app_packages"
python -m unittest discover tests
```

They use scratch collections.

## Kanji readings

`anki\typed\furigana.txt.gz` says which part of a word's reading belongs to which kanji, for 235,860 words. It is made from [JmdictFurigana](https://github.com/Doublevil/JmdictFurigana) by Doublevil (release 2.3.1+2026-10-25), which is built from JMdict. JMdict belongs to the Electronic Dictionary Research and Development Group, and both are under the Creative Commons Attribution-ShareAlike licence.

To make the file again, download `JmdictFurigana.json.zip` from that project's releases, then:

```powershell
python tools\build_furigana.py JmdictFurigana.json.zip anki\typed\furigana.txt.gz
```
