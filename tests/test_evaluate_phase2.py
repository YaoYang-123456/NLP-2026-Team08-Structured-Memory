"""Exercise the phase-two evaluator with synthetic local transport responses."""

import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "src")]
import evaluate_phase2 as e
from run_qa import run, write_jsonl
from evidence_budget import EvidenceBudget


def response(answer):
    body = {"model": e.JUDGE_MODEL, "usage": {"prompt_tokens": 10, "completion_tokens": 1, "total_tokens": 11},
            "choices": [{"finish_reason": "stop", "message": {"content": answer}}]}
    return io.BytesIO(json.dumps(body).encode())


class PhaseTwoScoreTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cache = Path(os.environ.get("QA_TOKENIZER_CACHE", ROOT / "data/tokenizer-cache"))
        try:
            EvidenceBudget(4096, cls.cache)
        except (ValueError, ImportError) as exc:
            raise unittest.SkipTest(f"Prepare requirements-qa.txt and the offline counter cache: {exc}")

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.question = dict(sample_id="synthetic", qa_index=0, category=1, question="Capital of France?")
        self.labels = self.root / "labels.json"
        self.labels.write_text(json.dumps([{**self.question, "answer": "Paris"}]), encoding="utf-8")
        self.keys = e.keyed_labels(self.labels)
        self.judge = self.root / "judgments.json"
        self.enterContext(patch.dict(os.environ, DEEPSEEK_API_KEY="offline-test-only"))
        self.client = self.enterContext(patch("urllib.request.build_opener")).return_value

    def batch(self, variant, method="S2", kind="event"):
        directory = self.root / f"{method}-{variant}-{kind}"
        inputs = directory.with_suffix(".jsonl")
        block = {"kind": kind, "text": "Paris is the capital.", "source_ids": ["D1:1"]}
        write_jsonl(inputs, [dict(self.question, contexts=[block])])
        self.client.open.side_effect = [response("Paris")]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(run(inputs, ROOT / "configs/qa-phase2.json", method, directory,
                                 False, variant=variant, tokenizer_cache=self.cache), 0)
        return directory

    def score(self, dirs):
        runs = e.load_runs(dirs, self.keys, self.cache)
        self.client.open.side_effect = [response("yes") for _ in dirs]
        e.run_phase2_judge(runs, self.keys, self.judge)
        return e.evaluate_phase2(dirs, self.labels, self.judge, tokenizer_cache=self.cache)

    def test_s1_keeps_a_identity_separate_from_s2(self):
        dirs = [self.batch("A", "S1")]
        summary, rows = self.score(dirs)
        self.assertEqual(summary["method"], "S1")
        self.assertEqual(summary["paired"], {})
        self.assertEqual(summary["variants"]["A"]["correct"], 1)
        self.assertEqual([(r["variant"], r["method"]) for r in rows], [("A", "S1")])
        saved = e.read_json(self.judge)
        saved["items"][0]["method"] = "S2"
        self.judge.write_text(json.dumps(saved), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "identity"):
            e.evaluate_phase2(dirs, self.labels, self.judge, tokenizer_cache=self.cache)

    def test_s2_triplet_still_required_and_ordered(self):
        dirs = [self.batch(v) for v in ("A", "N", "M")]
        summary, rows = self.score(dirs)
        self.assertEqual([r["variant"] for r in rows], ["M", "N", "A"])
        self.assertEqual(set(summary["paired"]), {"M_vs_N", "M_vs_A", "N_vs_A"})
        for group in (dirs[:1], dirs[:2], dirs[1:] + [self.batch("A", "S1")]):
            with self.subTest(group=group), self.assertRaises(ValueError):
                e.load_runs(group, self.keys, self.cache)

    def test_s1_rejects_other_variant_or_synthesis(self):
        for group in ([self.batch("M", "S1")], [self.batch("A", "S1", "synthesis")]):
            with self.subTest(group=group), self.assertRaises(ValueError):
                e.load_runs(group, self.keys, self.cache)
