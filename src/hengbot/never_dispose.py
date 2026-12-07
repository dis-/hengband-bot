"""What a character never sells, destroys or drops (owner 2026-11-20, 2026-12-01).

Owner, verbatim: 「魔力復活の薬は魔道具術師が99Fと100Fをクリアするための非常に重要なアイテムである。
絶対に売ってはならない。」 -- the Potion of Restore Mana refills a Magic-Eater's absorbed powers
(spells-status.cpp restore_mana(magic_eater=true)).  n1-b life-411 deposited the ones it found,
and the full-Home relief took them out and sold them (11-20 02:57, 03:59, 05:36).

Owner 2026-12-01, verbatim: 「n1-a 破壊の杖を何本失ったか数えて、破壊の杖を守るような動きを入れる
必要がある」 (``kept_staff``).  n1-a life-546 (Rogue, 2026-11-28 22:51 to 12-01 07:36, the
snapshots' messages) bought 30 Staves of *Destruction* for 2,313,988 gold (77,133 each, 126
charges) and picked up 6; it lost 34: 19 burnt or dissolved in the pack (destruction_staff_guard)
and 15 empty ones sold by the bot itself at the Magic shop (policy_shop ``_find_device_sale``: an
empty staff was retention surplus unless this stay's Tower recharge was planned, and no device
rule called it useful) for 79,773 gold.  The Tower recharges an empty staff to 5 charges for
3,750 (destruction_means, building-recharger.cpp:173-176); each sold one was bought again at the
Black Market for 50-99k.  An empty staff is the cheapest staff there is, so the staff of a class
that uses it as an item (class_roles ``keeps_device_staves``) is never disposed of, charged or
empty; it goes to the Home when the pack does not keep it (``deposit`` is no disposal sink), and
the Tower's recharge takes it back when the uses run short (destruction_means
``home_recharge_take``).  The Magic-Eater keeps its own rules (absorbed, the capped staff
destroyed by me_device_policy.home_fate).

``disposal_refused`` is the hard rule: the item reservation refuses every sale, destroy and
surplus sink for it (item_reservation ``item_reserved_by_other``), whichever owner asks, and the
selectors that pick a disposal ask it too (item_fate ``supply_kept``, overweight_departure
``shed_candidates``).  No hengbot import beyond the model and the class predicates, so the
reservation layer can read it.
"""
from __future__ import annotations

from typing import Any

from hengbot.class_roles import keeps_device_staves
from hengbot.model import SV_POTION_RESTORE_MANA, SV_STAFF_DESTRUCTION, TVAL_POTION, TVAL_STAFF

PLAYER_CLASS_MAGIC_EATER = 16
# The reservation sinks that take an item out of the character's possession.
DISPOSAL_SINKS = frozenset({"sell", "destroy", "home-full-sale", "overweight-surplus", "drop"})


def never_disposed(snapshot: Any, item: Any) -> bool:
    """A Potion of Restore Mana of a Magic-Eater (known kind)."""
    return bool(snapshot is not None and snapshot.player.class_id == PLAYER_CLASS_MAGIC_EATER
                and item.tval == TVAL_POTION and item.sval == SV_POTION_RESTORE_MANA
                and getattr(item, "aware", True))


def kept_staff(snapshot: Any, item: Any) -> bool:
    """A Staff of *Destruction* (any charges, known or not) of a class that uses it as an item."""
    return bool(snapshot is not None and keeps_device_staves(snapshot.player.class_id)
                and item.tval == TVAL_STAFF and item.sval == SV_STAFF_DESTRUCTION)


def disposal_refused(snapshot: Any, item: Any) -> bool:
    """No owner sells, destroys or drops ``item`` (``never_disposed`` or ``kept_staff``)."""
    return never_disposed(snapshot, item) or kept_staff(snapshot, item)


# The command key each disposal sink sends (item_reservation ``item_command``): the destroy
# ``0<n>k<letter>`` for ``destroy`` and the relief's ``overweight-surplus``, ``d`` for the drop and
# for a store sale (policy_constants ``SELL_KEY``; the store also takes ``s``).
SINK_COMMANDS = {"destroy": "k", "overweight-surplus": "k", "drop": "d",
                 "sell": "ds", "home-full-sale": "ds"}


def inscription_refused(item: Any, sink: str) -> bool:
    """``item``'s inscription asks the game to confirm the command ``sink`` sends: ``!<command>`` or
    ``!*`` (inventory/inventory-util.cpp:155-184 get_item_allow: 「本当に...ですか? [y/n]」, even in
    the destroy's force mode).

    An inscribed protection is a decision not to dispose of the item (the bot writes ``!k`` on
    its cast books, realm_spells ``@ma!k``); no rule answers that prompt, so no rule picks such an
    item for the sink.  n1-a life-546 2026-12-07 14:38: the overweight relief sent ``01ka`` for a
    spare 仙術の魔法書[入門書] {@ma!k}, the game asked 「本当に2冊の Lv1 仙術の魔法書[入門書]
    {@ma!k}ですか? [y/n]」 and nobody answered (stuck-prompt, store-settled stop)."""
    inscription = getattr(item, "inscription", "") or ""
    commands = SINK_COMMANDS.get(sink, "")
    return bool(commands) and any(
        inscription[index + 1:index + 2] in ("*", *commands)
        for index, char in enumerate(inscription) if char == "!")


def sink_refused(snapshot: Any, item: Any, sink: str) -> bool:
    """No owner sends ``sink``'s disposal for ``item``: the hard rule (``disposal_refused``) or its
    inscribed protection (``inscription_refused``).  The item reservation's one answer."""
    return sink in DISPOSAL_SINKS and (disposal_refused(snapshot, item)
                                      or inscription_refused(item, sink))
