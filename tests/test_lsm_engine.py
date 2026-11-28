from __future__ import annotations

import pytest

from lsm_engine import LSMEngine


def test_put_get_and_missing_key() -> None:
    engine = LSMEngine()
    engine.put("alpha", "one")

    assert engine.get("alpha") == "one"
    assert engine.get("missing") is None


def test_newest_value_wins_across_memtable_and_runs() -> None:
    engine = LSMEngine()
    engine.put("key", "old")
    assert engine.flush() == 1
    engine.put("key", "new")
    assert engine.flush() == 1

    assert engine.get("key") == "new"


def test_tombstone_survives_flush_and_compaction() -> None:
    engine = LSMEngine()
    engine.put("key", "value")
    engine.flush()
    assert engine.delete("key") is True
    engine.flush()

    assert engine.get("key") is None
    assert engine.compact() == 1
    assert engine.get("key") is None


def test_delete_missing_key_returns_false() -> None:
    engine = LSMEngine()

    assert engine.delete("missing") is False
    assert engine.get("missing") is None


def test_scan_is_sorted_and_prefix_filtered() -> None:
    engine = LSMEngine()
    engine.put("b/2", "two")
    engine.put("a/1", "one")
    engine.put("a/2", "two")
    engine.delete("a/1")

    assert list(engine.scan("a/")) == [("a/2", "two")]
    assert list(engine.scan()) == [("a/2", "two"), ("b/2", "two")]


def test_flush_noop_and_stats() -> None:
    engine = LSMEngine()

    assert engine.flush() == 0
    engine.put("a", "1")
    assert engine.stats() == {
        "memtable_entries": 1,
        "immutable_runs": 0,
        "run_entries": 0,
    }
    assert engine.flush() == 1
    assert engine.stats()["immutable_runs"] == 1


def test_rejects_empty_key_and_non_string_value() -> None:
    engine = LSMEngine()

    with pytest.raises(ValueError):
        engine.put("", "value")
    with pytest.raises(TypeError):
        engine.put("key", 42)  # type: ignore[arg-type]
