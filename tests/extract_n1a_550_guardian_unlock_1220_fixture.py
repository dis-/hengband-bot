"""Extract tests/fixtures/n1a-550-guardian-unlock-1220/ (tests/test_n1a_550_guardian_unlock_1220_recorded.py).

Source (copied read-only from the viewing server): n1-a life-550's town-arrival checkpoint
``jsonlog/town-arrival/20261220-100506.327309852-turn12642701`` (Amberite Chaos Warrior Lv48,
build bot-0d4e53528) in C:/hengband-backups/pdca/n1a-550-progress-1220/town-arrival/: its
``board.json`` (the arrival board, the visit that picked the Orc cave 23F) and, from its
``policy.pkl``, the caster's spell lists the policy held (``_realm_spell_lists``: the *Destruction*
spell's reliability the 50F+ landings read).

    PYTHONPATH="src;tests;." python tests/extract_n1a_550_guardian_unlock_1220_fixture.py
"""
import json
import lzma
from pathlib import Path

VISIT = Path("C:/hengband-backups/pdca/n1a-550-progress-1220/town-arrival/"
             "20261220-100506.327309852-turn12642701")
TARGET = Path(__file__).with_name("fixtures") / "n1a-550-guardian-unlock-1220"
PRESET = 9 | lzma.PRESET_EXTREME


def main():
    import tests  # noqa: F401 -- isolate runtime files before policy imports
    from hengbot.latch_onset_capture import restore_checkpoint_bytes
    from hengbot.policy import HengbotPolicy
    from hengbot.town_arrival_checkpoint import policy_file
    TARGET.mkdir(parents=True, exist_ok=True)
    policy = restore_checkpoint_bytes(HengbotPolicy, policy_file(VISIT).read_bytes())
    lists = {str(book): listing for book, listing in policy._realm_spell_lists.items()}
    case = {"board": json.loads((VISIT / "board.json").read_text(encoding="utf-8")),
            "realm_spell_lists": lists}
    path = TARGET / "arrival.json.xz"
    path.write_bytes(lzma.compress(json.dumps(case, ensure_ascii=False).encode("utf-8"),
                                   preset=PRESET))
    print(path.name, path.stat().st_size)


if __name__ == "__main__":
    main()
