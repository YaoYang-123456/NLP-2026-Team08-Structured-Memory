import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from event_reader import RULE, EventReader


def event(i, body="A visit to Rome."):
    uid = f"sample/event/{i}"
    return {
        "id": uid,
        "kind": "event",
        "source_ids": [uid, f"sample/D1:{i}"],
        "text": body,
        "vector": [1.0, float(i)],
        "parent": None,
        "position": None,
    }


class ReaderTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.reader = EventReader(os.environ["QA_TOKENIZER_CACHE"])

    def test_protected_inputs(self):
        for bank in [
            [],
            [dict(event(0), kind="synthesis_sentence")],
            [dict(event(0), answer="Rome")],
            [event(1), dict(event(2), id="other/event/2")],
        ]:
            with self.subTest(bank=bank), self.assertRaises(ValueError):
                self.reader.rank_events(bank, "Where?", [1, 0])

    def test_reading_rule_is_the_only_prompt_change(self):
        q = "Which city?"
        ranked = self.reader.rank_events([event(0)], q, [1, 0])
        plain = self.reader.messages(ranked, q, guided=False)
        guide = self.reader.messages(ranked, q)
        self.assertEqual(plain[0], guide[0])
        self.assertEqual(guide[1]["content"].replace(RULE + "\n\n", ""), plain[1]["content"])
        self.assertNotIn("sample/D1", guide[1]["content"])
        with self.assertRaises(ValueError):
            self.reader.messages(ranked, q, 3000)

    def test_whole_event_boundary_and_fallback(self):
        long = "Rome " * 2200 + "final detail"
        ranked = self.reader.rank_events([event(0, long), event(1)], "Rome?", [1, 0])
        short = self.reader.messages(ranked, "Rome?", 2048)[1]["content"]
        full = self.reader.messages(ranked, "Rome?", 4096)[1]["content"]
        self.assertIn("A visit to Rome.", short)
        self.assertNotIn("Rome Rome", short)
        self.assertIn(long, full)


if __name__ == "__main__":
    unittest.main()
