"""The remembered loadout searches: computed ahead in the dungeon, read by the town.

Owner, twice (2026-11-24 08:04 「探索に時間がかかるようなら、準備の探索中に裏で走らせておいて要件を満たす
組み合わせができたら記憶するなど、工夫を考えて」; 2026-12-17 21:45 「装備組み合わせの計算に時間が
かかるのであれば、探索中に計算を事前に走らせておくなど工夫すること。この指示は二度目。」): the town's
equipment search is computed while the character explores (loadout_worker, a separate process) and
remembered here; the town reads the answer.

One question, one computation: the remembered answer IS the town's search, run earlier.  The key
(``search_key``) names every input the search reads, as ``prepare_warrior_optimization`` derives
them just before it searches (warrior_optimization ``_search_memory_key`` lists them): the items
with their flags (``optimizer_item_projection``), the worn set, the pinned and excluded ids, the
evaluator's inputs (level, stats, skills, HP, the calibration's constants, the Magic-Eater's
powers), the encounters' depth and the monster knowledge, the required flags of every pass, the
depth band and the destination's and gate's floors, the finale's mode, the *Destruction* means,
the ammunition's kinds, the rules table and the code (``CODE_DIGEST``: another build may choose
otherwise).  The search is deterministic in these: its time limits only cut it (``timed_out``,
``search_capped``, the finale's ``complete``), and a cut answer is never used as an answer here.

At the town the same key is computed: an entry with the key, complete, is the result as if just
computed (``exact``); otherwise the town searches as it does without a memory, and remembers.
Nothing else of the memory reaches the worn target (no seeds): whether the worker finished first
never changes which set the town wears, only how long the town takes.  The one reader of an older
answer is the finale's owned set (finale_owned_answer, coordinator 2026-12-25), which is not worn.

The file (``MEMORY_FILE`` beside the life's records, the policy's ``_loadout_memory_path``) holds
the newest ``KEEP_ENTRIES`` entries.  It is written whole to a temporary name and renamed, and
read only when its digest checks: a partial or damaged file is ignored (no memory, the inline
search).  The results are pickled with the owned pieces by id (``persistent_id``) and bound to
the town's own catalogue objects when read, so a remembered result never carries the dungeon's
volatile item fields (names, fuel, inscriptions) into the town's plan.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import pickle
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping

from hengbot.equipment_optimizer import OwnedEquipment

MEMORY_FILE = "loadout-memory.pkl"
# The shelf evaluations' own memory (policy_equipment ``_shelf_candidate_worn``): their many keys
# would push the owned searches' answers out of the main file.
SHELF_MEMORY_FILE = "loadout-memory-shelf.pkl"
# The searches of this process: the town's seconds and searches (``note_town_search``) and how
# each prepare call was answered (``SearchMemory.note_answer``).
_TOWN_SEARCH: dict = {"seconds": 0.0, "searches": 0}
# Bumped when the entry's layout or the key's composition changes.
MEMORY_VERSION = 2
# The newest entries kept: the worker's ordinary and finale answers and the visit's own inline
# searches (n1-c life-244 2026-12-20: a visit asks at most 4 distinct keys); more only grows the
# file the arrival checkpoint copies.
KEEP_ENTRIES = 8
_MAGIC = b"HBLM2\n"

ANSWER_MEMORY = "memory"
ANSWER_SEARCH = "search"


def _code_digest() -> str:
    """A digest of the bot's sources (every ``hengbot/*.py``), read once at import.

    Read at import, not at the first search: the files on disk are the code this process runs
    only at its start.  A deploy changes it, so an answer an earlier build remembered is not
    used (the search code may have changed)."""
    digest = hashlib.sha256()
    package = Path(__file__).resolve().parent
    for path in sorted(package.glob("*.py")):
        digest.update(path.name.encode("utf-8"))
        digest.update(path.read_bytes())
    return digest.hexdigest()[:16]


CODE_DIGEST = _code_digest()


def _digest(value) -> str:
    from hengbot.warrior_optimization import _canonical_optimizer_input  # import cycle
    encoded = json.dumps(_canonical_optimizer_input(value), ensure_ascii=False,
                         separators=(",", ":"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def search_key(inputs: Mapping) -> tuple[str, dict[str, str]]:
    """The key of one search's inputs (warrior_optimization ``_search_memory_key`` composes
    them) and the digest of each input (the report names the inputs a missed key differs in);
    raises TypeError for an input with no canonical form (no memory then)."""
    parts = {name: _digest(value) for name, value in inputs.items()}
    parts["memory_version"] = str(MEMORY_VERSION)
    parts["code"] = CODE_DIGEST
    key = hashlib.sha256(json.dumps(parts, sort_keys=True).encode("ascii")).hexdigest()
    return key, parts


class _IdPickler(pickle.Pickler):
    """Pickles an OptimizationResult with every owned piece as its id."""

    def persistent_id(self, obj):
        if isinstance(obj, OwnedEquipment):
            return ("owned", obj.id)
        return None


class _IdUnpickler(pickle.Unpickler):
    """Binds the ids back to the reader's own catalogue objects."""

    def __init__(self, file, items_by_id: Mapping[str, OwnedEquipment]):
        super().__init__(file)
        self._items_by_id = items_by_id

    def persistent_load(self, pid):
        kind, item_id = pid
        if kind != "owned" or item_id not in self._items_by_id:
            raise pickle.UnpicklingError(f"unknown owned piece {item_id}")
        return self._items_by_id[item_id]


def dump_result(result) -> bytes:
    buffer = io.BytesIO()
    _IdPickler(buffer, protocol=pickle.HIGHEST_PROTOCOL).dump(result)
    return buffer.getvalue()


def load_result(blob: bytes, items: Iterable[OwnedEquipment]):
    return _IdUnpickler(io.BytesIO(blob), {item.id: item for item in items}).load()


@dataclass
class MemoryEntry:
    key: str
    mode: str                 # "ordinary" or "finale"
    complete: bool
    source: str               # "worker" or "inline"
    seconds: float            # the search's own seconds (the worker's, or the inline search's)
    created: float
    result: bytes = b""       # dump_result of the OptimizationResult
    report: list | None = None    # the loadout report's candidates, as the search wrote them
    parts: dict = field(default_factory=dict)   # the digest of each input (``search_key``)


def _encode(entries: list[MemoryEntry]) -> bytes:
    payload = pickle.dumps({"version": MEMORY_VERSION,
                            "entries": [entry.__dict__ for entry in entries]},
                           protocol=pickle.HIGHEST_PROTOCOL)
    return _MAGIC + hashlib.sha256(payload).hexdigest().encode("ascii") + b"\n" + payload


def _decode(data: bytes) -> list[MemoryEntry]:
    if not data.startswith(_MAGIC):
        return []
    rest = data[len(_MAGIC):]
    digest, _, payload = rest.partition(b"\n")
    if hashlib.sha256(payload).hexdigest().encode("ascii") != digest:
        return []
    try:
        loaded = pickle.loads(payload)
    except Exception:
        return []
    if not isinstance(loaded, dict) or loaded.get("version") != MEMORY_VERSION:
        return []
    entries = []
    for raw in loaded.get("entries", ()):
        try:
            entries.append(MemoryEntry(**raw))
        except TypeError:
            continue
    return entries


def write_atomic(path: Path, data: bytes) -> None:
    """``data`` at ``path`` whole or not at all (a temporary name, then a rename)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    with temporary.open("wb") as file:
        file.write(data)
        file.flush()
        os.fsync(file.fileno())
    os.replace(temporary, path)


# The file's entries by (path, size, mtime): a town decision reads the file once per change.
_READ_CACHE: dict[str, tuple[tuple[int, int], list[MemoryEntry]]] = {}


def read_entries(path: Path | None) -> list[MemoryEntry]:
    if path is None:
        return []
    try:
        stat = path.stat()
    except OSError:
        return []
    stamp = (stat.st_size, stat.st_mtime_ns)
    cached = _READ_CACHE.get(str(path))
    if cached is not None and cached[0] == stamp:
        return cached[1]
    try:
        entries = _decode(path.read_bytes())
    except OSError:
        entries = []
    _READ_CACHE[str(path)] = (stamp, entries)
    return entries


def store_entries(path: Path, new_entries: Iterable[MemoryEntry]) -> None:
    """Keep the complete ``new_entries`` (each replacing one of its key) with the newest others,
    ``KEEP_ENTRIES`` in all.  An incomplete answer is never kept: it answers nothing."""
    new_entries = [entry for entry in new_entries if entry.complete and entry.result]
    if not new_entries:
        return
    keys = {entry.key for entry in new_entries}
    kept = [old for old in read_entries(path) if old.key not in keys]
    kept.extend(new_entries)
    kept.sort(key=lambda old: old.created)
    kept = kept[-KEEP_ENTRIES:]
    try:
        write_atomic(path, _encode(kept))
    except OSError:
        return
    _READ_CACHE.pop(str(path), None)


class SearchMemory:
    """The town's view of the file: the answer of a key, if remembered complete.

    ``answer`` is how this search was answered (the loadout report's ``answer`` column);
    ``differs`` names, for a search not answered, the inputs in which its key differs from the
    newest remembered answer of the worker in the same mode (the report's ``differs``)."""

    def __init__(self, path: Path | None, *, now=time.time) -> None:
        self.path = path
        self.now = now
        self.answer: str | None = None
        self.answer_entry: MemoryEntry | None = None
        self.complete: bool | None = None
        self.key: str | None = None
        self.parts: dict[str, str] = {}
        self.differs: list[str] | None = None

    def note_answer(self, answer: str, entry: "MemoryEntry | None" = None) -> None:
        """How this search was answered (the report's column; the heartbeat's counts)."""
        self.answer, self.answer_entry = answer, entry
        _TOWN_SEARCH[f"answers_{answer}"] = _TOWN_SEARCH.get(f"answers_{answer}", 0) + 1

    def exact(self, key: str, parts: Mapping[str, str], mode: str,
              items: Iterable[OwnedEquipment]):
        """(entry, result) of a complete entry of ``key``, else (None, None)."""
        self.key, self.parts = key, dict(parts)
        entries = read_entries(self.path)
        for entry in reversed(entries):
            if entry.key != key or not entry.complete or not entry.result:
                continue
            try:
                return entry, load_result(entry.result, items)
            except Exception:
                return None, None
        worker = next((entry for entry in reversed(entries)
                       if entry.source == "worker" and entry.mode == mode), None)
        if worker is not None:
            self.differs = sorted(name for name in set(parts) | set(worker.parts)
                                  if parts.get(name) != worker.parts.get(name))
        return None, None

    def remember(self, key: str, mode: str, result, *, complete: bool, seconds: float,
                 report: list | None, source: str = "inline") -> None:
        """A complete answer under ``key`` (an incomplete one is not remembered)."""
        entry = self.entry(key, mode, result, complete=complete, seconds=seconds,
                           report=report, source=source)
        if self.path is not None and entry is not None:
            store_entries(self.path, [entry])

    def entry(self, key, mode, result, *, complete, seconds, report, source):
        if not complete or result is None or getattr(result, "best", None) is None:
            return None
        try:
            blob = dump_result(result)
        except Exception:
            return None
        return MemoryEntry(key=key, mode=mode, complete=True, source=source,
                           seconds=round(seconds, 3), created=self.now(), result=blob,
                           report=report, parts=dict(self.parts))


# The town's equipment searches of this process (the heartbeat's seconds; loadout_worker writes
# them with the worker's own to ``STATS_FILE``).
STATS_FILE = "equipment-search-seconds.json"


def note_town_search(seconds: float) -> None:
    """One town search of the policy (``_run_equipment_search``), all its calls together."""
    _TOWN_SEARCH["seconds"] += max(0.0, seconds)
    _TOWN_SEARCH["searches"] += 1


def town_search_totals() -> dict:
    return dict(_TOWN_SEARCH)
