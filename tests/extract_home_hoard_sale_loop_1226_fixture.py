"""Extract tests/fixtures/{n1a-550,n1d-024}-torch-sale-loop-1226/ (tests/test_home_hoard_sale_loop_1226_recorded.py).

Source: two town visits of build bot-edb375544 (2026-12-26), read-only copies in
C:/hengband-backups/pdca/home-hoard-sale-loop-1226/:

* ``n1a``: n1-a life-550 (Amberite Chaos Warrior Lv50), the server's
  ``~/hengbot-soak/n1-a/life-550/jsonlog/town-arrival/20261226-044430.862483834-turn23347535``;
  the visit walked the General store until ``loop-detected`` at 04:49:08.
  journal.jsonl.gz  sha256 f7a672b5f9fc4812b990c23cef7f811d6b06b8837e88d944eab5ed50259cebae
  policy.pkl        sha256 4de84c2c3e0b518bd5eb5c18ef6a32d61744de05e5a5b3ff5745b782b911f657
  sidecars.json     sha256 6b5113c6269c0749d6995c0376ec402e8f55d99a3c5be5241fe3ee06f886c04d
* ``n1d``: n1-d life-024 (Magic-Eater Lv28), the ``town-arrival/`` of the server's
  ``~/hengbot-soak/n1-d/life-024/incident-captures/20261226-044822-loop-detected``.
  journal.jsonl.gz  sha256 fe28fbe2ede5ad4d8e55b7e3f45b4906e092620f7c47b0111b6242a3111b4039
  policy.pkl        sha256 e8e41de07e43adb35b55c84e2adb9af95effe9ece3cab91039a8ecc1022ba81b
  sidecars.json     sha256 5874b86e084ab0a46e4aae18aeb14a8a6a71b7b80b6f422c9efdbf695f75b675

Kept: the journal rows through the third refused sale of the torch (``ROWS``), every copied sidecar
and ``pages.json.xz``, the last first page each store other than the Home showed in the kept rows,
for the simulated visit (tests/support/town_visit_sim.py).

    python tests/extract_home_hoard_sale_loop_1226_fixture.py <n1a visit dir> <n1d visit dir>
"""
import gzip
import json
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tests  # noqa: F401,E402 -- isolate live runtime files
from support.town_arrival_fixture import PRESET, extract  # noqa: E402

ROWS = {"n1a-550-torch-sale-loop-1226": 41, "n1d-024-torch-sale-loop-1226": 69}
HOME = 7


def main() -> None:
    for (name, count), source in zip(ROWS.items(), sys.argv[1:], strict=True):
        visit, fixture = Path(source), Path(__file__).with_name("fixtures") / name
        extract(visit, fixture, count)
        pages = {}
        with gzip.open(visit / "journal.jsonl.gz", "rt", encoding="utf-8") as stream:
            for _, text in zip(range(count), stream):
                row = json.loads(text)
                for line in [*row["inputs"], row["line"]]:
                    board = json.loads(line) if line else {}
                    store = board.get("store")
                    if store and store["store_type"] != HOME and not store.get("page_top"):
                        pages[str(store["store_type"])] = store
        (fixture / "pages.json.xz").write_bytes(lzma.compress(
            json.dumps(pages, ensure_ascii=False).encode("utf-8"), preset=PRESET))
        print(name, sorted(pages), sorted((path.name, path.stat().st_size) for path in fixture.iterdir()))


if __name__ == "__main__":
    main()
