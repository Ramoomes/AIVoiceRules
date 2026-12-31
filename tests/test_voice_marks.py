"""Deterministic conversion checks. No external engine or audio generation."""
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "skills/ruaccent/scripts/normalize_marks.py"
spec = importlib.util.spec_from_file_location("normalize_marks", SCRIPT)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class VoiceMarks(unittest.TestCase):
    def test_matching(self):
        cases = [
            ("горы", "гор+ы", "горы́"),
            ("В горах.", "В гор+ах.", "В гора́х."),
            ("Горы", "Г+оры", "Го́ры"),
            ("Уна и Ренли", "+Уна и Р+енли", "У́на и Ре́нли"),
            ("Ступенями лестницы", "Ступ+енями лестницы", "Ступе́нями лестницы"),
            ("Ступенями развития", "Ступен+ями развития", "Ступеня́ми развития"),
            ("C++ и 2+2", "C++ и 2+2", "C++ и 2+2"),
            ("+А и А+Б", "+А и +А+Б", "+А и А́+Б"),
            ("ёлки ⚡\t\r\n", "ёлки ⚡\t\r\n", "ёлки ⚡\t\r\n"),
            ("всё", "вс+ё", "всё́"),
            ("по-русски", "по-р+усски", "по-ру́сски"),
            ("е\u0308лка", "+ёлка", "ё́лка"),
            ("", "", ""),
            ("Слово", "Слово", "Слово"),
        ]
        for clean, candidate, expected in cases:
            with self.subTest(clean=clean, candidate=candidate):
                self.assertEqual(module.convert(clean, candidate), expected)

    def test_refuses_invalid(self):
        cases = [
            ("елки", "ёлки"), ("слово", "слова"), ("слово", "сл+во"),
            ("слово", "слово+"), ("слово", "+слово"), ("слово", "сл++ово"),
            ("гора", "гор"), ("гора", "горa"), ("гора", "г ора"),
            ("гора", "гор+а!"), ("гора́", "гор+а"), ("гора", "гора́"),
            ("A", "+A"), ("C++", "C+"), ("Тест\n", "Тест"),
        ]
        for clean, candidate in cases:
            with self.subTest(clean=clean, candidate=candidate):
                with self.assertRaises(ValueError):
                    module.convert(clean, candidate)

    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, q = Path(tmp)/"plain.txt", Path(tmp)/"marked.txt"
            p.write_bytes("У подножия горы.\r\n".encode())
            q.write_bytes("У подножия гор+ы.\r\n".encode())
            r = subprocess.run([sys.executable, str(SCRIPT), str(p), str(q)], capture_output=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout, "У подножия горы́.\r\n".encode())
            self.assertEqual(p.read_bytes(), "У подножия горы.\r\n".encode())
            q.write_bytes("У подножия горы!".encode())
            r = subprocess.run([sys.executable, str(SCRIPT), str(p), str(q)], capture_output=True)
            self.assertNotEqual(r.returncode, 0)
            self.assertEqual(r.stdout, b"")


if __name__ == "__main__":
    unittest.main()
