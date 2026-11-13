# Typed

An Anki add-on that keeps what you type into `kiku_typed` cards.

Anki's review log keeps the rating and the time of each answer, but drops the text. Typed keeps the text too, so a later look at the reviews can say how a word was missed: left blank, a dropped long vowel, or another word's reading.

Built for Anki 26.9.

## How it works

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

Details:

- **Only Anki's reviewer.** Answers given in WoW (Anki Circle), at Tidepool's block page or on a phone never reach the add-on. They have a review but no row.
- **The rating is yours.** The card shows whether the text matched. The row keeps what was typed and the rating you gave.
- **Undo** removes the review from Anki's log and leaves the row. Join on `revlog.id` to leave those out.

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

They use a scratch collection.
