"""Extract tests/fixtures/n1b-472-realm-attack-spells-1228/ (tests/test_n1b_472_realm_attack_spells_1228_recorded.py).

Source: n1-b life-472 (Amberite Warrior-Mage Lv40, 231 mana), Angband 64F, 2026-12-27 12:39-12:51.  ROOT
holds the boards of every ``ranged:*`` and ``melee*`` decision of those minutes with the decision taken on
each, cut by turn from the life's state.jsonl and bot-decisions.jsonl on the viewing server.

    python tests/extract_n1b_472_realm_attack_spells_1228_fixture.py
"""
import gzip
import hashlib
import json
import lzma
from pathlib import Path

SOURCE = Path("C:/hengband-backups/pdca/realm-attack-spells-1228/boards.jsonl.gz")
DIGEST = "36c007e79b4b2e5fe7decf6b652e349c5112551f1c4bb7d2c3312de8e889bcd2"
FIXTURE = Path(__file__).with_name("fixtures") / "n1b-472-realm-attack-spells-1228"
# グレート・ドラコリッチ on a ray, アラクノトロン off the rays, 青ライネル (immune to fire),
# カミカゼ・ハウンド behind a corner; a blow at the hostile beside it (13504084).
TURNS = (13501713, 13504084, 13507374, 13510220, 13520059)


def main():
    data = SOURCE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == DIGEST
    kept = {}
    for line in gzip.decompress(data).decode("utf-8").splitlines():
        row = json.loads(line)
        live = row["decisions"][-1]
        if live["turn"] in TURNS:
            kept[live["turn"]] = {"reason": live["reason"], "key": live["key"], "board": row["board"]}
    assert tuple(sorted(kept)) == TURNS
    FIXTURE.mkdir(parents=True, exist_ok=True)
    path = FIXTURE / "boards.json.xz"
    path.write_bytes(lzma.compress(json.dumps(kept, ensure_ascii=False).encode("utf-8"), preset=9))
    print(path.stat().st_size)


if __name__ == "__main__":
    main()
