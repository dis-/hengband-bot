"""Extract tests/fixtures/n1a-546-every-visit-1212/ and n1a-546-rebuy-loop-1212/
(tests/test_n1a_546_surplus_every_visit_1212_recorded.py).

Source: n1-a life-546 (Amberite Rogue Lv50, profile ``{"name": "free-a", "sell_surplus_artifacts":
true}``), the viewing server's town-arrival capture
``~/hengbot-soak/n1-a/life-546/jsonlog/town-arrival/20261212-122556.404967266-turn19775242/``,
copied read-only on 2026-12-12 to the worktree's untracked
``jsonlog/incidents-n1a-546-every-visit-1212/``:

  town-arrival/           22 rows (arrival turn 19775242, 12:25:56): back from the Mountain 45F by
                          recall (the dive's return trigger pack-full) with the pack 23/23 and the
                          Home 240/240; home:full-leave-with-surplus, one sale at the Alchemist, a
                          Home census, two purchases, and row 20 departs by
                          town:repetition-depart:recall (key ``rjj``)

  town-arrival/ (next)    20261212-122656.578661451-turn19775317 (arrival turn 19775317, 12:26:56):
                          only its boards of the towns the first journal never entered (0, 1, 2)

  rebuy-loop/             the incident capture
                          ``~/hengbot-soak/n1-a/life-546/incident-captures/
                          20261212-124510-town-blocked-overweight-surplus-rebuy-loop/town-arrival/``
                          (copied read-only the same day): 32 rows (arrival turn 19792712,
                          12:44:48, pack 23/23 at 239.7 lb of a 195.0 lb limit); row 27 destroys one
                          Ration as overweight surplus, row 30 buys one back and row 31 stops
                          town:blocked:overweight-surplus-rebuy-loop (build bot-f51945aeb)

Kept: every journal row (the large ledgers the restored policy does not read left out), and
``boards.json.xz`` (as tests/extract_n1a_546_staff_acquire_1211_fixture.py): for each town the
journal entered, the latest page of each store and the first board the town showed; towns 0-2
from the next arrival's journal (DECLARED: pages seen one minute later).

    python tests/extract_n1a_546_every_visit_1212_fixture.py
"""
import lzma
import json
from pathlib import Path

from extract_n1a_546_staff_acquire_1211_fixture import _boards
from support.town_arrival_fixture import PRESET, extract

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1a-546-every-visit-1212"
VISIT = ROOT / "town-arrival" / "20261212-122556.404967266-turn19775242"
# The next arrival (12:26:56, turn 19775317): its boards of towns 0-2 (the inn trips of a Q25
# preparation and the Black Market tour), which this visit's journal never entered.
NEXT = ROOT / "town-arrival" / "20261212-122656.578661451-turn19775317"
FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-every-visit-1212"
ROWS = 22
REBUY = ROOT / "rebuy-loop" / "town-arrival"
REBUY_FIXTURE = Path(__file__).with_name("fixtures") / "n1a-546-rebuy-loop-1212"
REBUY_ROWS = 32
LEFT_OUT = frozenset({"_loadout_report_path", "_equipment_journal_path",
                      "_overweight_surplus_record_path", "_map_memory_record_path",
                      "_character_dump_path"})


def main():
    extract(VISIT, FIXTURE, ROWS, LEFT_OUT)
    boards = _boards(VISIT)
    later = _boards(NEXT)
    for town, board in later["towns"].items():
        if town not in boards["towns"]:
            boards["towns"][town] = board
            boards["pages"][town] = later["pages"].get(town, {})
    (FIXTURE / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        boards, ensure_ascii=False).encode("utf-8"), preset=PRESET))
    extract(REBUY, REBUY_FIXTURE, REBUY_ROWS, LEFT_OUT)
    (REBUY_FIXTURE / "boards.json.xz").write_bytes(lzma.compress(json.dumps(
        _boards(REBUY), ensure_ascii=False).encode("utf-8"), preset=PRESET))
    for fixture in (FIXTURE, REBUY_FIXTURE):
        print(sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
