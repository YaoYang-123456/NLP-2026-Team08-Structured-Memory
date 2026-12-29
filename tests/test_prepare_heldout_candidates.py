"""Candidate preparation against a synthetic held-out bank; no real QA is read."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src')]
import prepare_d_candidates as command
import run_mn
import run_context_packing
from structmem_retrieve import file_hash
import test_heldout_mn as fixtures


class PreparationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.HeldoutMNTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.root = root = self.fixture.root
        for relative in ('configs/locomo-smoke.json', 'scripts/prepare_d_candidates.py',
                         'src/hybrid_retrieval.py', 'src/flat_rag.py',
                         'scripts/anchor_context_pilot.py', 'src/heldout_mn.py'):
            target = root / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        p = root / 'configs/locomo-phase2-heldout.json'
        value = json.loads(p.read_text(encoding='utf-8'))
        value['phase1_manifest_sha256'] = file_hash(root / 'configs/locomo-smoke.json')
        p.write_text(json.dumps(value), encoding='utf-8')
        self.encoder = Mock()
        self.encoder.encode.side_effect = lambda texts: [[1.] + [0.]*383 for _ in texts]
        self.patches = [patch.object(command, 'ROOT', root),
                        patch.object(command, '__file__', str(root / 'scripts/prepare_d_candidates.py')),
                        patch.object(command, 'SentenceTransformerEmbeddings', return_value=self.encoder)]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def prepare(self, **kw):
        return command.prepare(self.fixture.index, self.fixture.q, self.root / 'cache',
                               self.root / 'prepared', **kw)

    def test_prepared_bundle_passes_b_and_a_controls(self):
        manifest = self.prepare(split='heldout')
        folder = self.root / 'prepared'
        self.assertEqual(manifest['dependency_status'], 'pending_C_mapping')
        self.assertFalse((folder / 'dependencies.json').exists())
        direct = run_mn.run(folder / 'bundle.jsonl', self.fixture.q, self.root / 'mn',
                            self.fixture.cache, heldout_memory_index=self.fixture.index)
        rows = [json.loads(line) for line in (folder / 'bundle.jsonl').read_text(encoding='utf-8').splitlines()]
        deps = {'version':'synthetic-C-test-only','status':'provisional', 'bundle_sha256':manifest['bundle_sha256'],
                'rows':[{'sample_id':r['sample_id'],'qa_index':r['qa_index'],
                         'dependencies':{u['id']:[] for u in r['units'] if u['kind']=='synthesis_sentence'}} for r in rows]}
        path = self.root / 'deps.json'
        path.write_text(json.dumps(deps), encoding='utf-8')
        combined = run_context_packing.run(folder / 'bundle.jsonl', self.fixture.q, path,
                    self.root / 'a', self.fixture.cache, heldout_memory_index=self.fixture.index)
        for key in ('questions_sha256','memory_index_sha256','sentence_index_sha256',
                    'bundle_sha256','ordered_parents_sha256','ordered_rankings_sha256'):
            self.assertEqual(direct[key], combined[key])
        for variant in ('M','N'):
            self.assertEqual(file_hash(self.root / 'mn' / (variant+'.inputs.jsonl')),
                             file_hash(self.root / 'a/controls' / (variant+'.inputs.jsonl')))

    def test_default_development_rejects_heldout_before_encoding(self):
        with self.assertRaises(ValueError):
            self.prepare()
        self.encoder.encode.assert_not_called()

    def test_changed_source_or_question_rejected_before_encoding(self):
        for path in (self.fixture.q, self.root / 'configs/locomo-smoke.json', self.fixture.index):
            original = path.read_bytes()
            path.write_bytes(original+b' ')
            with self.subTest(path=path.name), self.assertRaises(ValueError):
                self.prepare(split='heldout')
            path.write_bytes(original)
        self.encoder.encode.assert_not_called()

if __name__ == '__main__':
    unittest.main()
