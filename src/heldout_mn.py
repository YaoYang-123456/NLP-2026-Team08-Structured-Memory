"""Bind a held-out candidate bundle to A's question order and D's native export."""
import json
from pathlib import Path

from flat_rag import load_questions
from hybrid_retrieval import hybrid_rank, validate_parents
from structmem_retrieve import (file_hash, load_memory_index, memory_text, original_source_ids,
                                rank_points, read_json)

ROOT = Path(__file__).resolve().parents[1]


def load_heldout_memory(index_path, frozen):
    reference = read_json(ROOT / 'reports/phase2-d-heldout-synthesis-20261227.json')['memory']
    sentences = index_path.parent / 'sentence-index.jsonl'
    if (file_hash(index_path) != reference['memory_index_sha256'] or
            file_hash(sentences) != reference['sentence_index_sha256']):
        raise ValueError('Expected the shared held-out memory and sentence indexes from #94')
    index = read_json(index_path)
    sessions = frozen['splits']['heldout']
    if (index['split'] != 'heldout' or set(index['conversations']) != set(sessions) or
            index['source_conversations_sha256'] != frozen['output_sha256']['model/heldout.conversations.json']):
        raise ValueError('Native memory does not match the held-out split')
    memories, _ = load_memory_index(index_path, sessions)
    with sentences.open(encoding='utf-8') as stream:
        sources = {r['parent_id']: r['source_ids'] for r in map(json.loads, stream)}
    return memories, sources


def native_parents(sid, bank, query_vector, sources):
    parents = []
    for point in rank_points(bank['synthesis'], query_vector, 5):
        pid = f"{sid}/synthesis/{point['id']}"
        parents.append({'id': pid, 'text': memory_text(point, 'synthesis'), 'source_ids': sources[pid]})
    if len(parents) != 5:
        raise ValueError('Five native syntheses are required in the same conversation')
    return parents


def native_events(sid, bank):
    events = []
    for point in bank['event']:
        uid = f"{sid}/event/{point['id']}"
        events.append({'id': uid, 'kind': 'event', 'text': memory_text(point, 'event'),
                       'vector': point['vector'], 'source_ids': [uid] + original_source_ids(sid, point),
                       'parent': None, 'position': None})
    return events


def heldout_inputs(rows, questions, index_path, ranking, budget):
    frozen = read_json(ROOT / 'configs/locomo-phase2-heldout.json')
    if file_hash(questions) != frozen['output_sha256']['model/heldout.inputs.json']:
        raise ValueError('Expected the frozen, label-free heldout.inputs.json')
    if budget != 4096 or ranking != read_json(ROOT / 'configs/phase2-anchor-pilot.json')['ranking']:
        raise ValueError('Held-out ranking and budget must stay frozen')
    expected = load_questions(questions)
    if len(rows) != len(expected):
        raise ValueError('Held-out bundle must match every frozen question in order')
    for row, question in zip(rows, expected):
        if any(type(row[k]) is not type(v) or row[k] != v for k, v in question.items()):
            raise ValueError('Held-out bundle must match every frozen question in order')
    memories, sources = load_heldout_memory(index_path, frozen)
    events = {sid: native_events(sid, bank) for sid, bank in memories.items()}
    recall = read_json(ROOT / 'configs/phase2-coverage-pilot.json')
    if recall['dense_top_k'] != recall['lexical_top_k']:
        raise ValueError('Shared recall requires equal dense and lexical limits')

    fixed = {}
    for row in rows:
        sid, query = row['sample_id'], row['query_vector']
        parents = native_parents(sid, memories[sid], query, sources)
        if row['parents'] != parents:
            raise ValueError('Held-out parents differ from the native top five in text, order or sources')
        fixed[sid, row['qa_index']] = parents
        units = row['units']
        validated = validate_parents(units, parents)
        positions = {(pid, i) for pid, p in validated.items() for i in range(len(p['spans']))}
        sentences = [u for u in units if u['kind'] == 'synthesis_sentence']
        if ({(u['parent'], u['position']) for u in sentences} != positions or
                any(u['id'] != f"{u['parent']}/sentence/{u['position']}" for u in sentences)):
            raise ValueError('Expected every original sentence with its canonical position ID')
        selected = sorted((u for u in units if u['kind'] == 'event'), key=lambda u: u['id'])
        recalled = hybrid_rank(events[sid], query, row['question'], ranking, top_k=recall['dense_top_k'])
        if selected != recalled['units']:
            raise ValueError('Held-out event candidates differ from the shared native recall')
    return {(q['sample_id'], q['qa_index']): q for q in expected}, fixed
