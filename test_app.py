import unittest
import app


class Review(unittest.TestCase):
    def test_sample(self):
        out = app.run({})
        self.assertEqual(out["stats"]["Windows"], 8)
        self.assertEqual(out["stats"]["Review"], 2)
        self.assertEqual(len(app.run({"view":"review"})["rows"]), 2)

    def test_repeatable(self):
        self.assertEqual(app.run({}), app.run({}))

    def test_duplicates(self):
        raw = app.SAMPLE.read_text()
        with self.assertRaises(ValueError):
            app.parse(raw + raw.splitlines()[1])

    def test_schema(self):
        for text in ["", "user,password", app.SAMPLE.read_text().replace(",12,", ",-1,")]:
            with self.assertRaises(ValueError):
                app.parse(text)

    def test_order(self):
        values = [row[2] for row in app.run({})["rows"]]
        self.assertEqual(values, sorted(values, reverse=True))
