"""The file of kanji readings: how it's made (tools/build_furigana.py) and
read (sounds.py). Neither needs Anki.
"""
import gzip
import importlib.util
import pathlib
import tempfile
import unittest
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


build = _module("build_furigana", ROOT / "tools" / "build_furigana.py")
sounds = _module("typed_sounds", ROOT / "anki" / "typed" / "sounds.py")


def entry(text, reading, *parts):
    return {
        "text": text,
        "reading": reading,
        "furigana": [{"ruby": part[0], "rt": part[1]} if isinstance(part, tuple) else {"ruby": part} for part in parts],
    }


ENTRIES = [
    entry("結果", "けっか", ("結", "けっ"), ("果", "か")),
    entry("結論", "けつろん", ("結", "けつ"), ("論", "ろん")),
    entry("会社", "かいしゃ", ("会", "かい"), ("社", "しゃ")),
    entry("株式会社", "かぶしきがいしゃ", ("株", "かぶ"), ("式", "しき"), ("会", "がい"), ("社", "しゃ")),
    entry("学生", "がくせい", ("学", "がく"), ("生", "せい")),
    entry("繰り返す", "くりかえす", ("繰", "く"), "り", ("返", "かえ"), "す"),
    entry("今日", "きょう", ("今日", "きょう")),
    entry("頁", "ページ", ("頁", "ページ")),
    entry("ひらがな", "ひらがな", "ひらがな"),
]


class Sound(unittest.TestCase):
    def test_a_reading_that_ends_in_small_tsu_is_the_full_one(self):
        forms = Counter({"けつ": 9, "けっ": 5, "けち": 1})
        self.assertEqual(build.sound("けっ", forms, Counter({"けつ": 4, "けっ": 3})), "けつ")
        self.assertEqual(build.sound("なっ", Counter({"なっ": 2, "のう": 9}), Counter({"なっ": 2})), "なっ")

    def test_a_voiced_reading_that_never_starts_a_word_is_the_unvoiced_one(self):
        self.assertEqual(build.sound("がい", Counter({"かい": 9, "がい": 3}), Counter({"かい": 5})), "かい")
        self.assertEqual(build.sound("がく", Counter({"がく": 9}), Counter({"がく": 5})), "がく")
        self.assertEqual(build.sound("ぱっ", Counter({"はつ": 9, "ぱつ": 2, "ぱっ": 1}), Counter({"はつ": 5})), "はつ")


class File(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(
            build.lines(ENTRIES),
            [
                "今日\t今日|きょう",
                "会社\t会|かい 社|しゃ",
                "学生\t学|がく 生|せい",
                "株式会社\t株|かぶ 式|しき 会|がい|かい 社|しゃ",
                "結果\t結|けっ|けつ 果|か",
                "結論\t結|けつ 論|ろん",
                "繰り返す\t繰|く り 返|かえ す",
                "頁\t頁|ぺーじ",
            ],
        )

    def test_reading_the_file_back(self):
        with tempfile.TemporaryDirectory() as folder:
            path = pathlib.Path(folder) / "furigana.txt.gz"
            with gzip.open(path, "wt", encoding="utf-8") as handle:
                handle.write("\n".join(build.lines(ENTRIES)) + "\n")

            self.assertEqual(
                sounds.load(path, {"結果", "繰り返す", "今日", "株式会社"}),
                {
                    ("結果", "けっか"): [("結", "けっ", "けつ"), ("果", "か", "か")],
                    ("繰り返す", "くりかえす"): [("繰", "く", "く"), ("り", None, None), ("返", "かえ", "かえ"), ("す", None, None)],
                    ("今日", "きょう"): [("今日", "きょう", None)],
                    ("株式会社", "かぶしきがいしゃ"): [
                        ("株", "かぶ", "かぶ"),
                        ("式", "しき", "しき"),
                        ("会", "がい", "かい"),
                        ("社", "しゃ", "しゃ"),
                    ],
                },
            )


if __name__ == "__main__":
    unittest.main()
