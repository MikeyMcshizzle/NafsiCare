"""Small, in-memory LSM-tree-style key/value engine.

This implementation is intended for local development and tests. It is not
persistent, distributed, encrypted, or appropriate for storing patient,
clinical, or other sensitive data.
"""

from __future__ import annotations

from dataclasses import dataclass
from threading import RLock
from typing import Iterable, Iterator


@dataclass(frozen=True, slots=True)
class _Entry:
    version: int
    value: str | None


class LSMEngine:
    """Thread-safe string key/value store with a memtable and immutable runs.

    Writes land in the in-memory memtable. ``flush`` creates a sorted run;
    reads consult the memtable and then runs newest-first. ``compact`` merges
    runs while retaining only the newest value (or tombstone) for each key.
    All state is volatile and is lost when the process exits.
    """

    def __init__(self) -> None:
        self._lock = RLock()
        self._sequence = 0
        self._memtable: dict[str, _Entry] = {}
        self._runs: list[tuple[tuple[str, _Entry], ...]] = []

    def put(self, key: str, value: str) -> None:
        """Insert or replace a value for a non-empty string key."""
        self._validate_key(key)
        if not isinstance(value, str):
            raise TypeError("value must be a string")
        with self._lock:
            self._sequence += 1
            self._memtable[key] = _Entry(self._sequence, value)

    def get(self, key: str) -> str | None:
        """Return a value, or ``None`` if absent or deleted."""
        self._validate_key(key)
        with self._lock:
            entry = self._find(key)
            return entry.value if entry is not None else None

    def delete(self, key: str) -> bool:
        """Write a tombstone; return whether a live value existed before it."""
        self._validate_key(key)
        with self._lock:
            existed = (entry := self._find(key)) is not None and entry.value is not None
            self._sequence += 1
            self._memtable[key] = _Entry(self._sequence, None)
            return existed

    def flush(self) -> int:
        """Move the current memtable into a sorted immutable run.

        Returns the number of entries flushed. A no-op flush returns zero.
        """
        with self._lock:
            if not self._memtable:
                return 0
            run = tuple(sorted(self._memtable.items()))
            self._runs.insert(0, run)
            count = len(run)
            self._memtable.clear()
            return count

    def compact(self) -> int:
        """Merge all immutable runs into one newest-value-per-key run.

        Tombstones are retained so deleted keys cannot reappear from older
        runs. Returns the number of entries in the resulting run.
        """
        with self._lock:
            if not self._runs:
                return 0
            newest: dict[str, _Entry] = {}
            for run in self._runs:
                for key, entry in run:
                    current = newest.get(key)
                    if current is None or entry.version > current.version:
                        newest[key] = entry
            self._runs = [tuple(sorted(newest.items()))] if newest else []
            return len(newest)

    def scan(self, prefix: str = "") -> Iterator[tuple[str, str]]:
        """Yield live key/value pairs in lexical order, optionally by prefix."""
        if not isinstance(prefix, str):
            raise TypeError("prefix must be a string")
        with self._lock:
            keys = set(self._memtable)
            for run in self._runs:
                keys.update(key for key, _ in run)
            results = []
            for key in sorted(keys):
                if not key.startswith(prefix):
                    continue
                entry = self._find(key)
                if entry is not None and entry.value is not None:
                    results.append((key, entry.value))
        yield from results

    def stats(self) -> dict[str, int]:
        """Return counts only; no stored keys or values are exposed."""
        with self._lock:
            return {
                "memtable_entries": len(self._memtable),
                "immutable_runs": len(self._runs),
                "run_entries": sum(len(run) for run in self._runs),
            }

    def _find(self, key: str) -> _Entry | None:
        newest = self._memtable.get(key)
        for run in self._runs:
            entry = self._binary_search(run, key)
            if entry is not None and (newest is None or entry.version > newest.version):
                newest = entry
        return newest

    @staticmethod
    def _binary_search(run: tuple[tuple[str, _Entry], ...], key: str) -> _Entry | None:
        low, high = 0, len(run)
        while low < high:
            middle = (low + high) // 2
            candidate, entry = run[middle]
            if candidate < key:
                low = middle + 1
            elif candidate > key:
                high = middle
            else:
                return entry
        return None

    @staticmethod
    def _validate_key(key: str) -> None:
        if not isinstance(key, str):
            raise TypeError("key must be a string")
        if not key:
            raise ValueError("key must not be empty")
