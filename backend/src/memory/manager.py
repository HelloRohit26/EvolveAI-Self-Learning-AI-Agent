"""High-level memory API used by the agent: episodic, semantic and procedural layers."""
import re
from typing import List

from src.config.settings import get_settings
from src.memory.schemas import MemoryRecord, MemoryType, RetrievedContext
from src.memory.vector_store import DEFAULT_USER, VectorMemoryStore

_LAYERS = [
    (MemoryType.EPISODIC, "Past Experiences (Episodic)"),
    (MemoryType.SEMANTIC, "Relevant Knowledge (Semantic)"),
    (MemoryType.PROCEDURAL, "Proven Strategies (Procedural)"),
]


_LEARNED_TYPES = [MemoryType.SEMANTIC, MemoryType.PROCEDURAL]

# Capitalised words that are not names of organisations, products or clients.
_NOT_ENTITIES = {
    "write", "return", "generate", "using", "reply", "create", "make", "build", "list", "give",
    "please", "what", "when", "where", "which", "how", "the", "this", "that", "with", "from", "for",
    "python", "json", "html", "http", "https", "sql", "api", "apis", "inr", "usd", "final", "answer",
    "january", "february", "march", "april", "may", "june", "july", "august", "september",
    "october", "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday",
    "saturday", "sunday", "today", "tomorrow", "yesterday", "true", "false", "none", "null",
}


def candidate_entities(text: str) -> List[str]:
    """Capitalised words (not sentence starters or common words) that may name an
    organisation, product or client, e.g. 'Zentra' in 'a message from Zentra Logistics'."""
    found: List[str] = []
    for sentence in re.split(r"(?<=[.!?:])\s+|\n+", text):
        words = re.findall(r"[A-Za-z][A-Za-z0-9&'-]*", sentence)
        for w in words[1:]:  # skip the first word: capitalised only because it starts the sentence
            if w[0].isupper() and len(w) >= 4 and w.lower() not in _NOT_ENTITIES and w not in found:
                found.append(w)
    return found


class MemoryManager:
    def __init__(self, persist_directory: str | None = None):
        s = get_settings()
        self.settings = s
        self.store = VectorMemoryStore(persist_directory=str(persist_directory or s.MEMORY_DIR))

    def save_episodic(
        self,
        task: str,
        plan: List[str],
        output: str,
        status: str,
        score: float | None = None,
        lessons: List[str] | None = None,
        user_id: str = DEFAULT_USER,
    ) -> bool:
        """Store what happened on a task (including failures, which are labelled as such)."""
        lines = [f"Task: {task}", f"Plan: {' | '.join(plan)}", f"Outcome: {output[:300]}"]
        if lessons:
            lines.append(f"Lessons: {'; '.join(lessons)}")
        record = MemoryRecord(
            memory_type=MemoryType.EPISODIC,
            content="\n".join(lines),
            user_id=user_id,
            metadata={"task": task[:100], "status": status, "score": score if score is not None else -1.0},
        )
        return self.store.add_memory(record, dedup_distance=self.settings.DEDUP_DISTANCE)

    def save_semantic(self, knowledge: str, topic: str = "general",
                      source_score: float = 0.0, user_id: str = DEFAULT_USER) -> bool:
        record = MemoryRecord(
            memory_type=MemoryType.SEMANTIC, content=knowledge, user_id=user_id,
            metadata={"topic": topic, "source_score": source_score},
        )
        return self.store.add_memory(record, dedup_distance=self.settings.DEDUP_DISTANCE)

    def save_procedural(self, workflow: str, domain: str = "general",
                        source_score: float = 0.0, user_id: str = DEFAULT_USER) -> bool:
        record = MemoryRecord(
            memory_type=MemoryType.PROCEDURAL, content=workflow, user_id=user_id,
            metadata={"domain": domain, "source_score": source_score},
        )
        return self.store.add_memory(record, dedup_distance=self.settings.DEDUP_DISTANCE)

    def retrieve_context(self, query: str, top_k: int | None = None,
                         user_id: str = DEFAULT_USER) -> RetrievedContext:
        """Relevant memories from all three layers. Irrelevant ones are dropped, not padded in."""
        top_k = top_k or self.settings.MEMORY_TOP_K
        sections, ids = [], []
        for mem_type, label in _LAYERS:
            results = self.store.search_memories(
                query=query, user_id=user_id, memory_type=mem_type, top_k=top_k,
                max_distance=self.settings.RETRIEVAL_MAX_DISTANCE,
            )
            if not results:
                continue
            items = []
            for r in results:
                ids.append(r["id"])
                prefix = ""
                if mem_type == MemoryType.EPISODIC and r["metadata"].get("status") == "failed":
                    prefix = "[FAILED ATTEMPT - avoid repeating this] "
                items.append(f"- {prefix}{r['content']}")
            sections.append(f"### {label}\n" + "\n".join(items))

        sections.extend(self._recall_named_entity_rules(query, user_id, ids))
        return RetrievedContext(text="\n\n".join(sections), memory_ids=ids)

    def _recall_named_entity_rules(self, query: str, user_id: str, ids: List[str]) -> List[str]:
        """Handbook recall: if the task names an organisation (or product, client...) that
        several learned rules mention, bring ALL of those rules, even when the wording of
        the task is not semantically close to them. Vector search alone misses rules like
        'dates must be DD-MM-YYYY' for a task that merely says 'confirm a delivery'."""
        sections = []
        budget = self.settings.ENTITY_RULES_MAX
        for term in candidate_entities(query):
            if budget <= 0:
                break
            hits = self.store.get_by_text(term, user_id=user_id, memory_types=_LEARNED_TYPES)
            if len(hits) < self.settings.ENTITY_MIN_MEMORIES:
                continue  # one stray mention is not a "handbook"
            new = [h for h in hits if h["id"] not in ids][:budget]
            if not new:
                continue
            ids.extend(h["id"] for h in new)
            budget -= len(new)
            items = "\n".join(f"- {h['content']}" for h in new)
            sections.append(f"### House rules for {term} (recalled because the task mentions {term})\n{items}")
        return sections

    def record_outcome(self, memory_ids: List[str], success: bool) -> int:
        """Credit/blame the memories that were used, then prune ones that keep not helping."""
        self.store.record_usage(memory_ids, success)
        return self.store.prune(self.settings.PRUNE_MIN_USES, self.settings.PRUNE_MIN_SUCCESS_RATE)

    def close(self) -> None:
        self.store.close()
