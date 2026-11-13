"""Which part of a word's reading belongs to which kanji.

Read from furigana.txt.gz, which tools/build_furigana.py makes from
JmdictFurigana. Nothing here imports Anki.
"""
import gzip
import re

KANJI = re.compile(r"[一-鿿々]")


def hiragana(text):
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def load(path, texts):
    """The parts of the given words, as {(text, reading): [(part, reading, sound)]}.

    A word is in once for each reading it has. reading is None for the kana
    between kanji. sound is set when the part is one kanji: けつ for 結, read
    けっ in 結果. The reading in the key is in hiragana.
    """
    found = {}
    with gzip.open(path, "rt", encoding="utf-8") as lines:
        for line in lines:
            text, _, written = line.rstrip("\n").partition("\t")
            if text not in texts:
                continue
            parts = []
            for piece in written.split(" "):
                part, _, rest = piece.partition("|")
                if not rest:
                    parts.append((part, None, None))
                    continue
                reading, _, family = rest.partition("|")
                parts.append((part, reading, (family or reading) if KANJI.fullmatch(part) else None))
            found[text, "".join(hiragana(reading or part) for part, reading, _ in parts)] = parts
    return found
