"""Extract tests/fixtures/n1a-546-equip-home-1130/.

Source: n1-a life-546's loop-detected stop of 2026-11-30 11:31:55 (Amberite Rogue CL44, build
bot-9c0ecae04), copied read-only from the viewing server's
incident-captures/20261130-113155-loop-detected/town-arrival/ (the checkpoint of 11:31:08, turn
8409396; the snapshots left out) to the worktree's untracked .pdca-n1a-546/incident-captures/.

The fixture keeps the checkpoint (``policy.pkl``), the whole visit's 55 journal rows (the ring's
equipment deposit, the weight deposit, the shovel shelved by the Home deposit on row 10 while the
equipment transaction meant to deposit it, deposit-missing on row 12, the closed transaction's
catalogue acquisition on rows 13-17, the Home's third unsatisfied pass on row 28 and
town:blocked:equipment-home-unavailable on rows 31-54), the sidecar files
(tests/support/town_arrival_fixture.extract) and the character dump the game wrote for row 20's
periodic ``C`` dump (the server's user/bot_rogue2.txt of 11:31:34, the last dump of the life):
the arrival's sidecar holds the previous visit's dump, and the dump read after row 20 picks the
visit's next store.

    python tests/extract_n1a_546_equip_home_1130_fixture.py
"""
import lzma
from pathlib import Path

from support.town_arrival_fixture import PRESET, extract

SOURCE = Path(__file__).resolve().parents[1] / ".pdca-n1a-546"
CAPTURE = next((SOURCE / "incident-captures").glob("20261130-113155-*"))
VISIT = CAPTURE / "town-arrival"
ROW_20_DUMP = CAPTURE / "bot_rogue2-row20-113134.txt"
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-equip-home-1130"
ROWS = 55
DUMP_FILE = "character-dump-row20.txt.xz"


def main() -> None:
    extract(VISIT, TARGET, ROWS)
    (TARGET / DUMP_FILE).write_bytes(lzma.compress(ROW_20_DUMP.read_bytes(), preset=PRESET))
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
