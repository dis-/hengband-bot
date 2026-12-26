"""Extract tests/fixtures/n1a-550-resistance-reserve-1225/ (tests/test_resistance_reserve_1225_recorded.py).

Source: n1-a life-550 (Amberite Chaos Warrior Lv50, Angband 93-95F), live 2026-12-25 04:56-05:07.
Read-only copies (scp) in C:/hengband-backups/pdca/n1a-550-spell-finale-prep-1225/:

  fx/{a,b,c,d}.jsonl   the lines of the snapshots archive up to each of the four Resistance quaffs
  bot-decisions.jsonl(.1)  the live decisions (reason, key) of those boards
  town-arrival/20261225-051517...  the next town arrival's live policy: its spell lists
                       (realm_spells ``POLICY_LISTS``) and the Home counts kept across the trip

Kept: the last ``WINDOW`` boards on the quaff's floor up to each quaff, unmodified, the live
(turn, reason, key) of each (the decision's last row), the spell lists and the Home counts.

    python tests/extract_n1a_550_resistance_reserve_1225_fixture.py
"""
import tests  # noqa: F401 -- isolate live runtime files

import json
import lzma
from pathlib import Path
from tempfile import TemporaryDirectory

from hengbot import angband_finale, realm_spells
from replay_town_arrival import restore

ROOT = Path("C:/hengband-backups/pdca/n1a-550-spell-finale-prep-1225")
ARRIVAL = ROOT / "town-arrival" / "20261225-051517.418919164-turn21400091"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-550-resistance-reserve-1225"
WINDOW = 6


def _xz(name, value):
    text = json.dumps(value, ensure_ascii=False)
    (FIXTURE / name).write_bytes(lzma.compress(text.encode("utf-8"), preset=9))


def main():
    FIXTURE.mkdir(parents=True, exist_ok=True)
    windows = []
    for name in "abcd":
        boards = [json.loads(line) for line in
                  (ROOT / "fx" / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]
        floor = boards[-1]["floor"]["level"]
        windows.append([board for board in boards[-WINDOW:] if board["floor"]["level"] == floor])
    turns = {board["turn"] for window in windows for board in window}
    live = {}
    for name in ("bot-decisions.jsonl.1", "bot-decisions.jsonl"):
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row.get("turn") in turns:
                live[row["turn"]] = [row["turn"], row["reason"], row["key"]]
    with TemporaryDirectory() as scratch:
        policy = restore(ARRIVAL, Path(scratch))
        lists = getattr(policy, realm_spells.POLICY_LISTS)
        counts = angband_finale.memory(policy).home_counts
    _xz("windows.json.xz", windows)
    _xz("live.json.xz", sorted(live.values()))
    _xz("spell-lists.json.xz", [[book, {**listing, "rows": sorted(listing["rows"].items())}]
                                for book, listing in lists.items()])
    _xz("home-counts.json.xz", [[*kind, count] for kind, count in counts.items()])
    print([(window[-1]["turn"], live.get(window[-1]["turn"])) for window in windows])
    print("home", counts)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
