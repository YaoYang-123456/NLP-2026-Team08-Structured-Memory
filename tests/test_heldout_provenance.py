from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from heldout_provenance import compare


class ProvenanceTests(unittest.TestCase):
    key = {"sample_id": "c", "qa_index": 0, "category": 1}
    catalog = {"c/D1:1", "c/D1:2", "other/D1:1"}

    def packed(self, event):
        return {**self.key, "contexts": [
            {"kind": "event", "source_ids": ["c/event/example", event, event]},
            {"kind": "synthesis", "source_ids": ["c/synthesis/example", "c/D1:1"]},
        ]}

    def test_split_fields_and_distinguish_inheritance(self):
        label = {"evidence": ["D1:1 D1:2", "D1:1", "D4:7"]}
        groups = {"N": self.packed("c/D1:1"), "A": self.packed("c/D1:2")}
        n, a = compare(self.key, label, self.catalog, groups)
        self.assertEqual((a["references"], a["locatable"]), (4, 3))
        self.assertEqual((n["event_hits"], n["combined_hits"]), (2, 2))
        self.assertEqual((a["event_hits"], a["combined_hits"]), (1, 3))
        self.assertEqual((a["event_lost_vs_N"], a["combined_lost_vs_N"]), (2, 0))
        self.assertEqual(a["combined_added_vs_N"], 1)

    def test_empty_official_list_preserves_the_row(self):
        rows = list(compare(self.key, {"evidence": []}, self.catalog, {"N": self.packed("c/D1:2")}))
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["references"], rows[0]["combined_hits"]), (0, 0))

    def test_rejects_cross_conversation_malformed_and_unknown_messages(self):
        for sid in ("other/D1:1", "c/D1,1", "c/D2:5"):
            with self.subTest(sid=sid), self.assertRaises(ValueError):
                list(compare(self.key, {"evidence": ["D1:1"]}, self.catalog, {"N": self.packed(sid)}))
