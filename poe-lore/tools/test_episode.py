import unittest
import episode

class TestEpisode(unittest.TestCase):
    def test_clean(self):
        self.assertEqual(episode.strip_marks("у горы́"), "у горы")
    def test_invalid_mark(self):
        with self.assertRaises(ValueError):
            episode.strip_marks("у го́р́ы")
    def test_malformed_id(self):
        with self.assertRaises(ValueError):
            episode.script_blocks("<!-- AUDIO:EP004-A002 -->\\nЗверь." ,"EP004")
    def test_metadata_not_spoken(self):
        self.assertEqual(episode.script_blocks("# title\n<!-- AUDIO:EP004-A001 -->\nГрех.\n<!-- FACTS:F01 -->","EP004"),{"EP004-A001":"Грех."})
    def test_script_markup(self):
        with self.assertRaises(ValueError):
            episode.script_blocks("<!-- AUDIO:EP004-A001 -->\n# title","EP004")
    def test_number(self):
        with self.assertRaises(ValueError):
            episode.script_blocks("<!-- AUDIO:EP004-A001 -->\nВ 40 году.","EP004")
    def test_short_exact(self):
        self.assertEqual(episode.locate_short("Один. Два. Три.","Два.","Три.")[2], "Два. Три.")
    def test_short_ambiguity(self):
        with self.assertRaises(ValueError):
            episode.locate_short("Грех. Грех. Зверь.","Грех.","Зверь.")
    def test_short_cut_inside(self):
        with self.assertRaises(ValueError):
            episode.locate_short("В горы. Зверь.","горы.","Зверь.")
    def test_takes_no_loss(self):
        s = "В горы ушёл путник. " * 30 + "Конец."
        m, t = episode.takes(s, "EP004-A001")
        self.assertEqual(episode.words(" ".join(t)), episode.words(s))
        self.assertGreater(len(m), 1)
    def test_duration(self):
        self.assertEqual(episode.stats("раз два три четыре")["seconds_est"],2.92)
    def test_empty(self):
        with self.assertRaises(ValueError):
            episode.script_blocks("<!-- AUDIO:EP001-A001 -->", "EP001")
if __name__=="__main__":
    unittest.main()
