"""Extract tests/fixtures/n1c-247-finale-supplies-short-1223/ (tests/test_n1c_247_finale_supplies_short_1223_recorded.py).

Source: n1-c life-247 (Magic-Eater, preparing the 99F/100F finale), the 2026-12-23 12:12:02 town
arrival (turn 4761272, decision_sequence_before 93660), the incident capture of the 12:12:49 stop
``town:blocked:finale-supplies-short:resistance,teleport:not-due:10:0`` (server
``~/hengbot-soak/n1-c/life-247/incident-captures/20261223-121249-town-blocked-finale-supplies-short-resistance,teleport-not-due-10-0/town-arrival``,
copied read-only to ``jsonlog/incidents-n1c-247-121249/town-arrival``; sha256 journal.jsonl.gz
1822e17d15b76c6d504a3cd0132509837c289c4d49944e52b7aee4cac6dd3f5c, policy.pkl
1482dac42800a3fb1a9f1a691d885a22516664ca4f884a65fa927498850a185f, sidecars.json
10795009f2b868ee21a3e22839ea679904b29eb1c95b89d70c5fcfed6689fa02).  Its 64 journal rows: the
finale swap and Home work (rows 3-37), the Alchemist (rows 38-44: 2 Word of Recall and a Restore
Strength bought, 55 Teleportation on its shelf at 53 gold; the Restore Wisdom pick goes Home
first), the Home and the Wisdom quaff (rows 45-52), the Alchemist again (rows 53-54: the Restore
Charisma pick goes Home first, the shop settled), the Home and the Charisma quaff (rows 55-60),
the stop (rows 61-63).

Kept: every journal row; the equipment and purchase-source journals left out (record only).

    python tests/extract_n1c_247_finale_supplies_short_1223_fixture.py
"""
from pathlib import Path

from support.town_arrival_fixture import extract

ROOT = Path(__file__).resolve().parents[1] / "jsonlog" / "incidents-n1c-247-121249" / "town-arrival"
FIXTURE = Path(__file__).with_name("fixtures") / "n1c-247-finale-supplies-short-1223"
ROWS = 64
LEFT_OUT = frozenset({"_equipment_journal_path", "_purchase_source_journal_path"})


def main():
    extract(ROOT, FIXTURE, ROWS, LEFT_OUT)
    print(sorted((path.name, path.stat().st_size) for path in FIXTURE.iterdir()))


if __name__ == "__main__":
    main()
