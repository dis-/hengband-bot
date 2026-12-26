"""Extract the fixtures of tests/test_toolless_set_1226_recorded.py.

Sources, read-only copies in C:/hengband-backups/pdca/n1b-fundraise-ascend-churn-1226/:

* ``tests/fixtures/n1b-472-toolless-set-1226/``: n1-b life-472 (build bot-3636ce866), the town
  arrival ``20261226-183412.711250670-turn11524293`` and its whole journal (4 rows, back from the
  Yeek cave 1F and down again); ``floor.jsonl.xz`` is the 1F board of turn 11524597 that visit
  went down to (state.jsonl, decision 10358 ``fundraise:ascend``).
* ``tests/fixtures/n1a-550-home-claim-1226/``: n1-a life-550, the town arrival
  ``20261226-184220.135050613-turn24435682``, its first 43 journal rows: the Outpost, then the
  Black Market tour's next town (row 42 is the first board there).

The loadout reports are left out, as in the other town-arrival fixtures.

    python tests/extract_toolless_set_1226_fixtures.py
"""
import json
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

ROOT = Path("C:/hengband-backups/pdca/n1b-fundraise-ascend-churn-1226")
FIXTURES = Path(__file__).with_name("fixtures")
FLOOR_TURN = 11524597
LEFT_OUT = frozenset({"_loadout_report_path"})


def main():
    target = FIXTURES / "n1b-472-toolless-set-1226"
    extract(ROOT / "jsonlog/town-arrival/20261226-183412.711250670-turn11524293", target, 4, LEFT_OUT)
    rows = [line for line in (ROOT / "st.jsonl").read_bytes().splitlines()
            if json.loads(line)["turn"] == FLOOR_TURN]
    (target / "floor.jsonl.xz").write_bytes(lzma.compress(rows[-1] + b"\n", preset=PRESET))
    extract(ROOT / "a550arr/20261226-184220.135050613-turn24435682",
            FIXTURES / "n1a-550-home-claim-1226", 43, LEFT_OUT)


if __name__ == "__main__":
    main()
