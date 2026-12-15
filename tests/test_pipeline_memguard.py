"""Memory floor guard: a run stops starting new videos (state kept) instead of the runner being killed."""
from types import SimpleNamespace

import lane.pipeline as pl


def _fake(made=3):
    notes = []
    obj = SimpleNamespace(made=made, report=SimpleNamespace(note=notes.append))
    return obj, notes


def test_low_memory_stops_below_floor(monkeypatch):
    monkeypatch.setattr(pl, "mem_available_mb", lambda: pl.MEM_FLOOR_MB - 1)
    obj, notes = _fake()
    assert pl.Runner.low_memory(obj) is True
    assert pl.Runner.low_memory(obj) is True
    assert len(notes) == 1 and "Stopping early" in notes[0]


def test_low_memory_ok_above_floor_or_unknown(monkeypatch):
    obj, notes = _fake()
    monkeypatch.setattr(pl, "mem_available_mb", lambda: pl.MEM_FLOOR_MB + 500)
    assert pl.Runner.low_memory(obj) is False
    monkeypatch.setattr(pl, "mem_available_mb", lambda: None)
    assert pl.Runner.low_memory(obj) is False
    assert notes == []


def test_mem_available_reads_meminfo_or_none():
    v = pl.mem_available_mb()
    assert v is None or v > 0
