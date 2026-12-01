r"""Extract tests/fixtures/n1a-546-home-full-unreachable-1201/.

Source: n1-a life-546's town:blocked:home-full-surplus-store-unreachable stop of 2026-12-01
11:22:56 (Rogue Lv50, build bot-925e8bdcf, turn 10416302), copied read-only from the viewing
server's incident-captures/20261201-112256-town-blocked-home-full-surplus-store-unreachable/
town-arrival/ (the checkpoint of 11:22:00, turn 10415143; the snapshots left out) to
C:\hengband-backups\pdca\captures\home-full-unreachable-1201\.

The fixture keeps the checkpoint (``policy.pkl``), all 101 journal rows of the visit (the
cross-town Black Market tour, rows 55-82; the Home's relief, rows 89-96; the stop, row 100) and
the sidecar files (tests/support/town_arrival_fixture.extract).

    python tests/extract_n1a_546_home_full_unreachable_1201_fixture.py [capture directory]
"""
import sys
from pathlib import Path

from support.town_arrival_fixture import extract

SOURCE = Path(r"C:\hengband-backups\pdca\captures\home-full-unreachable-1201")
TARGET = Path(__file__).with_name("fixtures") / "n1a-546-home-full-unreachable-1201"
ROWS = 101


def main() -> None:
    source = Path(sys.argv[1]) if len(sys.argv) > 1 else SOURCE
    visit = next((source / "incident-captures").glob("20261201-112256-*")) / "town-arrival"
    extract(visit, TARGET, ROWS)
    print(sorted((path.name, path.stat().st_size) for path in TARGET.iterdir()))


if __name__ == "__main__":
    main()
