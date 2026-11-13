"""Makes anki/typed/furigana.txt.gz from JmdictFurigana.json.

JmdictFurigana (https://github.com/Doublevil/JmdictFurigana) says which part
of a word's reading belongs to which kanji. One line is kept for each word
that has kanji:

    結果<TAB>結|けっ|けつ 果|か

The parts are separated by spaces. A kanji part is written kanji|reading, with
|sound added when the reading is a changed form of one of the kanji's sounds:
けっ for けつ before か, or がい for かい in the middle of a word. Kana between
the kanji stands as it is.

Usage: python tools/build_furigana.py JmdictFurigana.json[.zip] anki/typed/furigana.txt.gz
"""
import gzip
import json
import re
import sys
import zipfile
from collections import Counter, defaultdict

KANJI = re.compile(r"[一-鿿々]")
UNVOICED = dict(zip("がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ", "かきくけこさしすせそたちつてとはひふへほはひふへほ"))


def hiragana(text):
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in text)


def sound(form, forms, initial):
    """The sound that form is a changed form of, or form itself.

    forms counts every reading the kanji has across the dictionary, and
    initial counts those at the start of a word. A reading that ends in っ
    belongs to the commonest reading that ends in つ, く, ち or き instead. A
    voiced reading that never starts a word belongs to the unvoiced one, when
    that one does.
    """
    if form.endswith("っ"):
        full = [form[:-1] + tail for tail in "つくちき" if forms[form[:-1] + tail]]
        if full:
            form = max(full, key=forms.__getitem__)
    if form[0] in UNVOICED and not initial[form]:
        plain = UNVOICED[form[0]] + form[1:]
        if initial[plain]:
            form = plain
    return form


def lines(entries):
    """The lines of the file, sorted, for JmdictFurigana's entries."""
    forms, initial = defaultdict(Counter), defaultdict(Counter)
    for entry in entries:
        for index, part in enumerate(entry["furigana"]):
            if "rt" in part and KANJI.fullmatch(part["ruby"]):
                forms[part["ruby"]][hiragana(part["rt"])] += 1
                if index == 0:
                    initial[part["ruby"]][hiragana(part["rt"])] += 1

    out = set()
    for entry in entries:
        pieces = [entry["text"]] + [piece for part in entry["furigana"] for piece in part.values()]
        # Words without kanji have nothing to say, and the file's own
        # separators can't appear inside a word or a reading.
        if not any("rt" in part for part in entry["furigana"]) or any(re.search(r"[\s|]", piece) for piece in pieces):
            continue
        parts = []
        for part in entry["furigana"]:
            ruby = part["ruby"]
            if "rt" not in part:
                parts.append(ruby)
                continue
            reading = hiragana(part["rt"])
            written = f"{ruby}|{reading}"
            if KANJI.fullmatch(ruby):
                family = sound(reading, forms[ruby], initial[ruby])
                if family != reading:
                    written += f"|{family}"
            parts.append(written)
        out.add(entry["text"] + "\t" + " ".join(parts))
    return sorted(out)


def main(source, target):
    if source.endswith(".zip"):
        with zipfile.ZipFile(source) as archive:
            raw = archive.read(archive.infolist()[0].filename)
    else:
        with open(source, "rb") as handle:
            raw = handle.read()
    entries = json.loads(raw.decode("utf-8-sig"))
    made = lines(entries)
    with open(target, "wb") as handle:
        # No name and no time in the header, so the same input makes the same file.
        with gzip.GzipFile(filename="", mode="wb", fileobj=handle, mtime=0) as packed:
            packed.write(("\n".join(made) + "\n").encode("utf-8"))
    print(f"{len(made)} words with kanji, from {len(entries)} entries")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
