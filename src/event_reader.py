"""Build independent event-only prompts from native event units, without a synthesis index."""

import json
from pathlib import Path

from evidence_budget import EvidenceBudget
from hybrid_retrieval import hybrid_rank, select_contexts
from llm_client import build_messages

CONFIGS = Path(__file__).resolve().parents[1] / "configs"

RULE = """Use the question to decide which evidence is needed. For an explicit fact, check who did what and when. For a list, collect the distinct items across dates and speakers before answering. For a question that calls for inference (preference, prediction, comparison or likely explanation), give the best-supported inference from the person's history, even if it is not stated verbatim. Distinguish an inference from a recorded fact. When no evidence favors an answer, say I don't know. Keep the answer short and direct."""


class EventReader:
    def __init__(self, tokenizer_cache):
        self.config = json.loads((CONFIGS / "qa-phase2.json").read_bytes())
        self.rank = json.loads((CONFIGS / "phase2-anchor-pilot.json").read_bytes())["ranking"]
        self.budgets = {n: EvidenceBudget(n, tokenizer_cache) for n in (2048, 4096)}

    def rank_events(self, events, question, query_vector):
        """Pass only native events from one conversation. Rank the recall union again."""
        if not events or any(u["kind"] != "event" for u in events):
            raise ValueError("Expected a nonempty event bank")
        if len({u["id"].split("/")[0] for u in events}) != 1:
            raise ValueError("Events must belong to one conversation")
        # Score only the recall union a second time, matching the baseline candidate stage.
        recalled = hybrid_rank(events, query_vector, question, self.rank, top_k=120)
        return hybrid_rank(recalled["units"], query_vector, question, self.rank)

    def messages(self, ranked, question, budget=2048, guided=True):
        if budget not in self.budgets:
            raise ValueError("Choose a measured budget of 2048 or 4096")
        if any(u["kind"] != "event" for u in ranked["units"]):
            raise ValueError("The standalone reader excludes synthesis candidates")
        packed = select_contexts(ranked, [], "N", self.budgets[budget], self.rank)
        config = self.config
        if guided:
            # Add the instruction to the template, keeping question and evidence text opaque.
            template = config["method_prompts"]["S2"]
            before, separator, after = template.rpartition("Question: {question}")
            if not separator:
                raise ValueError("Unexpected S2 question format")
            guided_template = before + RULE + "\n\n" + separator + after
            config = dict(config, method_prompts={**config["method_prompts"], "S2": guided_template})
        return build_messages(config, "S2", {"question": question}, evidence=packed["evidence"])
