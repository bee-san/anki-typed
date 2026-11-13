# Typed

An Anki add-on for the `kiku_typed` cards of the Type decks. It does three things:

- **Keeps what you type.** Anki's review log keeps the rating and the time of each answer, but drops the text.
- **Shows the family after a miss.** Under the card's check: each kanji of the word, its sound, and other words that share both.
- **Makes family cards.** A typed card for each kanji sound that problem words share: 結 → けつ, for 結果, 結局 and 結婚.

Built for Anki 26.9.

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

Details:

- **Only Anki's reviewer.** Answers given in WoW (Anki Circle), at Tidepool's block page or on a phone never reach the add-on. They have a review but no row.
- **The rating is yours.** The card shows whether the text matched. The row keeps what was typed and the rating you gave.
- **Undo** removes the review from Anki's log and leaves the row. Join on `revlog.id` to leave those out.

## Families

A **family** is a kanji with one of its sounds, and the words you've studied that have it. The words come from the `Kiku` and `kiku_typed` notes. The sound is the plain one: けつ for 結 in both 結論 and 結果 (けっか), かい for 会 in both 会社 and 株式会社 (かぶしきがいしゃ).

A **problem word** has a card in the Type decks that is suspended, or has been missed five times or more.

The families are read in the background each time Anki opens the profile.

### After a miss

When the card's own check says the answer was wrong or missing, a line for each kanji goes under it: the kanji, its sound, and up to three other words that share both, the best known first.

![結局 answered wrongly: under the reading, 結 けつ with 結論 and 結果, then 局 きょく](docs/after-a-miss.png)

Nothing is added after a right answer, or for a word with one kanji and no other word to show.

### Family cards

**Tools → Add family cards** puts the cards in `Type::Families`. A family gets a card when:

- a problem word has it,
- at least two words share it (普段から beside 普段 counts as one word),
- fewer than three known words have it, where a known word has a review interval of 21 days or more and isn't a problem word,
- no typed card is the kanji on its own.

The front shows the kanji and up to four of the family's words. You type the sound. The back lists up to ten of the words with their readings, problem words first.

![The front of a family card: 報, with 報告 and 情報 under it, and the type box](docs/family-card.png)

The deck is made with the Type deck's preset and 15 new cards a day. Using the menu item again adds cards for new families and brings the words on the others up to date. It is one step to undo.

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
