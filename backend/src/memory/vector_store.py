"""ChromaDB-backed memory store with per-user namespaces, usage tracking and pruning."""
import logging
from typing import Any, Dict, List, Optional

import chromadb

from src.memory.schemas import MemoryRecord, MemoryType

logger = logging.getLogger(__name__)

COLLECTION_NAME = "evolve_ai_memory"
DEFAULT_USER = "default"


class VectorMemoryStore:
    def __init__(self, persist_directory: str):
        self.client = chromadb.PersistentClient(path=str(persist_directory))
        self.collection = self.client.get_or_create_collection(name=COLLECTION_NAME)
        self._migrate_legacy_records()

    # ------------------------------------------------------------------ utils
    @staticmethod
    def _where(user_id: str, memory_type: Optional[MemoryType] = None) -> Dict[str, Any]:
        if memory_type is None:
            return {"user_id": user_id}
        return {"$and": [{"user_id": user_id}, {"memory_type": memory_type.value}]}

    def _migrate_legacy_records(self) -> None:
        """Records saved before namespaces existed belong to the default user."""
        if self.collection.count() == 0:
            return
        data = self.collection.get(include=["metadatas"])
        ids, metas = [], []
        for mid, meta in zip(data["ids"], data["metadatas"]):
            meta = dict(meta or {})
            if "user_id" not in meta:
                meta.update(user_id=DEFAULT_USER, uses=0, successes=0)
                ids.append(mid)
                metas.append(meta)
        if ids:
            self.collection.update(ids=ids, metadatas=metas)
            logger.info("Migrated %d legacy memories to user '%s'", len(ids), DEFAULT_USER)

    # ------------------------------------------------------------------ write
    def add_memory(self, record: MemoryRecord, dedup_distance: float = 0.15) -> bool:
        """Save a memory. Returns False if a near-identical one already exists."""
        where = self._where(record.user_id, record.memory_type)
        if self.collection.count() > 0:
            existing = self.collection.query(
                query_texts=[record.content], n_results=1, where=where
            )
            dists = existing.get("distances") or [[]]
            if dists[0] and dists[0][0] < dedup_distance:
                return False

        metadata: Dict[str, Any] = {
            "memory_type": record.memory_type.value,
            "user_id": record.user_id,
            "created_at": record.created_at,
            "uses": 0,
            "successes": 0,
        }
        for k, v in record.metadata.items():
            metadata[k] = v if isinstance(v, (str, int, float, bool)) else str(v)

        self.collection.add(ids=[record.id], documents=[record.content], metadatas=[metadata])
        return True

    def record_usage(self, ids: List[str], success: bool) -> None:
        """Track whether memories injected into a task led to a passing result."""
        if not ids:
            return
        data = self.collection.get(ids=ids, include=["metadatas"])
        new_metas = []
        for meta in data["metadatas"]:
            meta = dict(meta)
            meta["uses"] = int(meta.get("uses", 0)) + 1
            meta["successes"] = int(meta.get("successes", 0)) + (1 if success else 0)
            new_metas.append(meta)
        self.collection.update(ids=data["ids"], metadatas=new_metas)

    def prune(self, min_uses: int, min_success_rate: float) -> int:
        """Delete learned (semantic/procedural) memories that keep failing to help."""
        data = self.collection.get(
            where={"memory_type": {"$in": [MemoryType.SEMANTIC.value, MemoryType.PROCEDURAL.value]}},
            include=["metadatas"],
        )
        doomed = []
        for mid, meta in zip(data["ids"], data["metadatas"]):
            uses = int(meta.get("uses", 0))
            if uses >= min_uses and int(meta.get("successes", 0)) / uses < min_success_rate:
                doomed.append(mid)
        if doomed:
            self.collection.delete(ids=doomed)
            logger.info("Pruned %d unhelpful memories", len(doomed))
        return len(doomed)

    # ------------------------------------------------------------------ read
    def search_memories(
        self,
        query: str,
        user_id: str = DEFAULT_USER,
        memory_type: Optional[MemoryType] = None,
        top_k: int = 3,
        max_distance: float | None = None,
    ) -> List[Dict[str, Any]]:
        """Semantic search, filtered by user and relevance, re-ranked by past usefulness."""
        total = self.collection.count()
        if total == 0:
            return []
        results = self.collection.query(
            query_texts=[query],
            n_results=min(top_k * 3, total),
            where=self._where(user_id, memory_type),
        )
        memories = []
        docs = (results.get("documents") or [[]])[0]
        for i, doc in enumerate(docs):
            dist = results["distances"][0][i]
            if max_distance is not None and dist > max_distance:
                continue
            meta = results["metadatas"][0][i]
            uses = int(meta.get("uses", 0))
            success_rate = int(meta.get("successes", 0)) / uses if uses else 0.5
            memories.append({
                "id": results["ids"][0][i],
                "content": doc,
                "metadata": meta,
                "distance": dist,
                # lower is better: relevance first, nudged by how often it helped before
                "rank": dist - 0.3 * (success_rate - 0.5),
            })
        memories.sort(key=lambda m: m["rank"])
        return memories[:top_k]

    def close(self) -> None:
        """Release file handles (needed on Windows before deleting the folder)."""
        try:
            self.client.close()
        except Exception:  # noqa: BLE001 - best effort
            logger.debug("Chroma client close failed", exc_info=True)

    def get_by_text(self, term: str, user_id: str = DEFAULT_USER,
                    memory_types: Optional[List[MemoryType]] = None, limit: int = 50) -> List[Dict[str, Any]]:
        """Exact (case-sensitive) text match, e.g. every learned rule that mentions 'Zentra'.
        Most useful first: memories that helped more often come first."""
        where: Dict[str, Any] = {"user_id": user_id}
        if memory_types:
            where = {"$and": [where, {"memory_type": {"$in": [m.value for m in memory_types]}}]}
        data = self.collection.get(where=where, where_document={"$contains": term},
                                   include=["documents", "metadatas"], limit=limit)
        rows = []
        for mid, doc, meta in zip(data["ids"], data["documents"], data["metadatas"]):
            uses = int(meta.get("uses", 0))
            rate = int(meta.get("successes", 0)) / uses if uses else 0.5
            rows.append({"id": mid, "content": doc, "metadata": meta, "rate": rate})
        rows.sort(key=lambda r: -r["rate"])
        return rows

    def count(self, user_id: Optional[str] = None) -> int:
        if user_id is None:
            return self.collection.count()
        return len(self.collection.get(where={"user_id": user_id}, include=[])["ids"])
