"""The build that made a record line, and the per-slot copy of the 50F+ lines.  Record only.

Nothing here is read on the decision path (tests/test_deep_metrics_1215.py checks that no
decision module imports it): arrival_record and speed_item_record call it when they write.

Why (owner 2026-12-15 「80F以降の判断の更新は効果を測定できるようにして」): the clear times grew
10-25 hours in the Angband 80-90F Ring of Speed hunt and the builds before and after could not be
compared, because (1) a life's ``jsonlog/`` (``arrivals.jsonl``, ``speed-items.jsonl``) is deleted
from the server some time after the life ends (the server's budget script removes whole
``life-NNN`` directories), and (2) a line did not name the build that made it.

- ``BUILD`` (``checkout_build()``, read once at import): the name of the checkout the process
  runs from (``src/hengbot`` two levels up, symlinks resolved), the same id the soak runner writes on every events.jsonl line
  (linux_soak.py ``Instance.log`` ``"build": self.code.name`` of the resolved code path, e.g.
  ``bot-0bc441724``).
- ``append_slot_copy(summary_path, name, text)``: the text a record has just appended to
  ``<life>/jsonlog/<name>`` is appended to ``<slot>/deep-metrics/<life>-<name>`` too, where
  ``<slot>`` is the life directory's parent (``~/hengbot-soak/n1-b``).  The budget script removes
  ``life-NNN`` directories and old runner outputs only, so the copy outlives the life.  A summary
  path that is not ``.../life-NNN/jsonlog/...`` (a local run, a test) gets no copy.  The copy is
  opened, appended, flushed and closed per write (a killed process loses no written line), and
  never raises: a failure is counted in ``failures`` and the primary file is unaffected.

Size: the copy is the life's own file again (arrival_record keeps a line ~550-700 bytes and drops
its ``HEAVY`` fields past 10 MB): measured 2026-12-15 on the baseline lives, 0.12-0.84 MB of
arrivals per life (n1-e life-011, 1,240 floors: 0.84 MB) and 0.4-24 KB of speed items.
"""
from __future__ import annotations

import re
from pathlib import Path

DIRECTORY = "deep-metrics"
JSONLOG = "jsonlog"
BUILD_CHARS = 40
_LIFE = re.compile(r"^life-\d+$")
failures = 0   # this process's failed copies (never raised)


def checkout_build() -> str:
    """The checkout's directory name (the events.jsonl ``build``)."""
    try:
        name = Path(__file__).resolve().parents[2].name
    except (OSError, IndexError, RuntimeError):
        name = ""
    return name[:BUILD_CHARS] or "?"


# Read once at import: arrival_record reads the constant, so no decision-time call is added
# (town_work_data_proof follows calls by their bare names).
BUILD = checkout_build()


def slot_copy_path(summary_path, name: str) -> Path | None:
    """``<slot>/deep-metrics/<life>-<name>`` for a summary in ``<slot>/<life>/jsonlog/``."""
    jsonlog = Path(summary_path).parent
    life = jsonlog.parent
    if jsonlog.name != JSONLOG or not _LIFE.match(life.name):
        return None
    return life.parent / DIRECTORY / f"{life.name}-{name}"


def append_slot_copy(summary_path, name: str, text: str) -> bool:
    """Append ``text`` to the slot's copy of ``name``; False (counted) when it could not."""
    global failures
    try:
        path = slot_copy_path(summary_path, name)
        if path is None:
            return False
        path.parent.mkdir(exist_ok=True)
        with path.open("a", encoding="utf-8") as file:
            file.write(text)
            file.flush()
        return True
    except Exception:  # noqa: BLE001 -- a record never stops the decision writer
        failures += 1
        return False
