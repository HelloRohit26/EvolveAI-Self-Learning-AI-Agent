from src.memory.manager import MemoryManager


def test_save_retrieve_and_user_isolation(tmp_path):
    mm = MemoryManager(persist_directory=str(tmp_path))
    assert mm.save_procedural("Always test Python code with edge cases like empty lists.", user_id="alice")
    # near-duplicate is rejected
    assert not mm.save_procedural("Always test Python code with edge cases like empty lists.", user_id="alice")

    alice = mm.retrieve_context("write a python function and test empty input", user_id="alice")
    bob = mm.retrieve_context("write a python function and test empty input", user_id="bob")
    assert "edge cases" in alice.text and alice.memory_ids
    assert bob.text == "" and bob.memory_ids == []


def test_irrelevant_memories_are_not_injected(tmp_path):
    mm = MemoryManager(persist_directory=str(tmp_path))
    mm.save_semantic("The capital of France is Paris.")
    ctx = mm.retrieve_context("sort a list of integers in python using merge sort")
    assert "Paris" not in ctx.text


def test_failed_episodes_are_labelled(tmp_path):
    mm = MemoryManager(persist_directory=str(tmp_path))
    mm.save_episodic("compute the sum of numbers 1 to 100", ["1. add"], "4950", status="failed", score=0.2)
    ctx = mm.retrieve_context("compute the sum of numbers 1 to 100")
    assert "[FAILED ATTEMPT" in ctx.text


def test_unhelpful_memories_get_pruned(tmp_path, monkeypatch):
    mm = MemoryManager(persist_directory=str(tmp_path))
    mm.save_procedural("Use recursion for every list problem.")
    ids = mm.retrieve_context("solve a list problem in python with recursion").memory_ids
    assert ids
    for _ in range(mm.settings.PRUNE_MIN_USES):
        mm.record_outcome(ids, success=False)
    assert mm.store.count() == 0


# ------------------------------------------------------------ handbook (entity) recall
from src.memory.manager import candidate_entities  # noqa: E402

CONFIRM_TASK = ("Write a short message from Zentra Logistics to customer Arun confirming that "
                "order 7781 will be delivered on 2 September 2026.")
ZENTRA_RULES = [
    "When writing customer messages for Zentra Logistics, format every date strictly as DD-MM-YYYY.",
    "End every Zentra Logistics customer message with the exact final line '— Team Zentra'.",
    "For Zentra Logistics, invoice IDs look like ZL-INV-<year>-<5 digit number>.",
]


def test_candidate_entities():
    assert candidate_entities(CONFIRM_TASK) == ["Zentra", "Logistics", "Arun"]
    assert candidate_entities("Write a Python function that returns JSON in March.") == []


def test_entity_recall_finds_rules_vector_search_misses(tmp_path):
    """Regression: in the benchmark this task got NO memories because the date rule was
    just past the distance cutoff (1.04 > 1.0)."""
    mm = MemoryManager(persist_directory=str(tmp_path))
    for rule in ZENTRA_RULES:
        mm.save_semantic(rule, topic="Zentra Logistics")
    ctx = mm.retrieve_context(CONFIRM_TASK)
    assert "DD-MM-YYYY" in ctx.text and "Team Zentra" in ctx.text
    assert "House rules for Zentra" in ctx.text
    assert len(ctx.memory_ids) == len(set(ctx.memory_ids))  # no duplicates


def test_entity_recall_respects_users_and_needs_two_mentions(tmp_path):
    mm = MemoryManager(persist_directory=str(tmp_path))
    for rule in ZENTRA_RULES:
        mm.save_semantic(rule, user_id="alice")
    assert "Zentra" not in mm.retrieve_context(CONFIRM_TASK, user_id="bob").text

    mm.save_semantic("Arun prefers short replies.", user_id="bob")  # a single stray mention
    assert "House rules" not in mm.retrieve_context(CONFIRM_TASK, user_id="bob").text
