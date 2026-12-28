"""Exercise the held-out contract without opening any real held-out QA data."""
import copy
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'src')]
import heldout_mn
import run_context_packing
import run_mn
from structmem_retrieve import EMBEDDING, UPSTREAM_REVISION, file_hash, memory_text, read_json
from test_structmem_retrieve import point, save, vector


class HeldoutMNTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = root = Path(temp.name)
        (root / 'configs').mkdir()
        (root / 'reports').mkdir()
        self.cache = Path(os.environ['QA_TOKENIZER_CACHE'])
        self.q = root / 'heldout.inputs.json'
        self.index = root / 'memory-index.json'
        self.bundle = root / 'bundle.jsonl'
        self.out = root / 'out'
        self.sid = sid = 'conv-fixture'
        questions = [dict(sample_id=sid, qa_index=i, question=f'Fixture {i}?', category=1) for i in (0, 1)]
        save(self.q, questions)
        save(root / 'configs/locomo-phase2-heldout.json', {
            'splits': {'heldout': [sid]}, 'output_sha256': {
                'model/heldout.inputs.json': file_hash(self.q),
                'model/heldout.conversations.json': 'a' * 64}})
        for fn in ('phase2-anchor-pilot.json', 'phase2-coverage-pilot.json'):
            (root / 'configs' / fn).write_bytes((ROOT / 'configs' / fn).read_bytes())
        event = point('e1')
        summaries = [point(f's{i}', 1., float(i), summary=True) for i in range(6)]
        save(root / 'events.json', [event])
        save(root / 'summaries.json', summaries)
        files = {kind: {'path': name, 'sha256': file_hash(root / name)}
                 for kind, name in [('event', 'events.json'), ('synthesis', 'summaries.json')]}
        save(self.index, {'split': 'heldout', 'synthetic': False, 'embedding': EMBEDDING,
                          'upstream_revision': UPSTREAM_REVISION, 'conversations': {sid: files},
                          'source_conversations_sha256': 'a' * 64})
        eid = f'{sid}/event/e1'
        parents, units, catalog = [], [], []
        for detailed in summaries:
            pid = f"{sid}/synthesis/{detailed['id']}"
            sources = [pid, eid]
            catalog.append(dict(parent_id=pid, source_ids=sources))
            parents.append(dict(id=pid, text=memory_text(detailed, 'synthesis'), source_ids=sources))
            units.append(dict(id=pid+'/sentence/0', kind='synthesis_sentence', parent=pid,
                              position=0, vector=vector(), text=detailed['payload']['summary'],
                              source_ids=sources))
        self.catalog = root / 'sentence-index.jsonl'
        self.jsonl(self.catalog, catalog)
        save(root / 'reports/phase2-d-heldout-synthesis-20261227.json', {'memory': {
            'memory_index_sha256': file_hash(self.index), 'sentence_index_sha256': file_hash(self.catalog)}})
        embedding = read_json(ROOT / 'configs/locomo-smoke.json')['embedding']
        self.rows = []
        for question in questions:
            self.rows.append(copy.deepcopy(dict(
                **question, query_vector=vector(), embedding=embedding, scope='fixture',
                parents=parents[:5], units=[dict(id=eid, text=memory_text(event, 'event'),
                    kind='event', source_ids=[eid], vector=vector(), parent=None, position=None), *units[:5]])))
        self.jsonl(self.bundle, self.rows)
        redirect = patch.object(heldout_mn, 'ROOT', root)
        redirect.start()
        self.addCleanup(redirect.stop)

    @staticmethod
    def jsonl(path, rows):
        path.write_text(''.join(json.dumps(r)+'\n' for r in rows), encoding='utf-8', newline='\n')

    def select(self, **kw):
        return run_mn.run(self.bundle, self.q, self.out, self.cache, heldout_memory_index=self.index, **kw)

    def test_standalone_and_a_controls_agree(self):
        direct = self.select()
        self.assertEqual(direct['split'], 'heldout')
        self.assertEqual(direct['memory_index_sha256'], file_hash(self.index))
        deps = self.root / 'deps.json'
        save(deps, {'version': 'test-only', 'status': 'provisional', 'bundle_sha256': file_hash(self.bundle),
                    'rows': [dict(sample_id=self.sid, qa_index=r['qa_index'],
                                  dependencies={u['id']: [] for u in r['units'][1:]}) for r in self.rows]})
        combined = self.root / 'combined'
        result = run_context_packing.run(self.bundle, self.q, deps, combined, self.cache,
                                         heldout_memory_index=self.index)
        for key in ('ordered_parents_sha256', 'ordered_rankings_sha256', 'questions_sha256', 'bundle_sha256'):
            self.assertEqual(direct[key], result[key])
        for variant in 'MN':
            fn = variant + '.inputs.jsonl'
            self.assertEqual(file_hash(self.out / fn), file_hash(combined / 'controls' / fn))

    def test_no_automatic_fallback_from_development(self):
        with self.assertRaisesRegex(ValueError, 'frozen input hash'):
            run_mn.run(self.bundle, self.q, self.out, self.cache)
        self.assertFalse(self.out.exists())

    def test_development_still_binds_the_original_archive(self):
        dev = self.root / 'development.inputs.json'
        dev.write_bytes(self.q.read_bytes())
        frozen = {'questions': read_json(dev), 'output_sha256': {dev.name: file_hash(dev)}}
        archive = self.root / 'reports/artifacts/s2-predictions-for-E-20261020.zip'
        archive.parent.mkdir()
        with zipfile.ZipFile(archive, 'w') as z:
            entries = [dict(sample_id=self.sid, qa_index=r['qa_index'],
                            contexts=[dict(kind='synthesis', text=p['text'], source_ids=p['source_ids'])
                                      for p in r['parents']]) for r in self.rows]
            z.writestr('predictions30.jsonl', '\n'.join(map(json.dumps, entries)))
        save(self.root / 'reports/phase2-memory-audit-20261103.json',
             {'inputs': {'prediction_archives': {archive.name: file_hash(archive)}}})
        with patch.object(run_mn, 'ROOT', self.root):
            allowed, fixed = run_mn.development_inputs(dev, frozen)
            self.assertEqual(len(allowed), 2)
            self.assertEqual(fixed[self.sid, 0], self.rows[0]['parents'])
            archive.write_bytes(archive.read_bytes()+b' ')
            with self.assertRaisesRegex(ValueError, 'archive hash mismatch'):
                run_mn.development_inputs(dev, frozen)

    def test_changed_questions_or_config(self):
        with self.assertRaisesRegex(ValueError, 'ranking and budget'):
            self.select(max_tokens=2048)
        bad = self.root / 'changed.json'
        save(bad, {'ranking': {'rrf_k': 61}})
        with self.assertRaisesRegex(ValueError, 'ranking and budget'):
            self.select(config_path=bad)
        self.q.write_bytes(self.q.read_bytes()+b' ')
        with self.assertRaisesRegex(ValueError, 'label-free'):
            self.select()

    def test_reject_missing_reversed_or_repeated_row(self):
        wrong_type = [dict(self.rows[0], qa_index=False), self.rows[1]]
        for rows in (self.rows[:1], self.rows[::-1], [self.rows[0]] * 2, wrong_type):
            self.jsonl(self.bundle, rows)
            with self.assertRaisesRegex(ValueError, 'in order'):
                self.select()

    def test_reject_embedding_metadata_without_device(self):
        self.rows[0]['embedding'] = EMBEDDING
        self.jsonl(self.bundle, self.rows)
        with self.assertRaisesRegex(ValueError, 'embedding mismatch'):
            self.select()

    def test_reject_wrong_parent_order_sources_and_missing_sentence(self):
        errors = {'order': 'native top five', 'source': 'native top five',
                  'missing': 'canonical position', 'position': 'canonical position',
                  'event': 'event candidates', 'label': 'Scoring annotations'}
        for change, message in errors.items():
            rows = copy.deepcopy(self.rows)
            row = rows[0]
            if change == 'order':
                row['parents'].reverse()
            elif change == 'source':
                row['parents'][0]['source_ids'].append(self.sid+'/extra')
            elif change == 'missing':
                row['units'].pop()
            elif change == 'position':
                row['units'][1]['id'] += '0'
            elif change == 'event':
                row['units'][0]['vector'] = vector(0., 1.)
            else:
                row['units'][0]['answer'] = 'forbidden'
            self.jsonl(self.bundle, rows)
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, message):
                self.select()
            self.assertFalse(self.out.exists())

    def test_reject_modified_indexes_and_native_data(self):
        for path in (self.index, self.catalog, self.root / 'summaries.json'):
            original = path.read_bytes()
            path.write_bytes(original+b' ')
            with self.subTest(file=path.name), self.assertRaises(ValueError):
                self.select()
            path.write_bytes(original)


if __name__ == '__main__':
    unittest.main()
