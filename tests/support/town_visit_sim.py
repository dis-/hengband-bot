"""A town visit driven to its departure through the public ``choose_key`` (melee S3, 2026-12-05).

The recorded town tests replay their journal rows: after the first decision that differs from the
recording the boards no longer follow the decisions.  ``TownVisit`` answers every decided key
itself instead (DECLARED CONSTRUCTED, store.cpp's observable effects only): a travel enters its
store, ``Escape`` leaves it, a Home deposit or take moves the stack (pages of the Home's
``page_size``), a purchase moves the units and the gold, a sale removes the units (no gold: the
sale price is not modelled unless the caller gives ``sale_price``), an inscription writes the
pack item's inscription, a wield or take-off
of a slot one kind fills alone or of a hand weapon (with the game's hand prompts and the take-off's
shift of the other hand, n1-b life-435 2026-12-07) moves the piece (``TownVisit.wear``), ``~9`` answers the
Home list of the current shelf, an identification spell (``m<book><spell><item>`` decided as
``identify:*``) makes the pack item fully known, a read of the Scroll of Word of Recall starts the recall, a force-mode destroy
(``0<count>k<letter>``) removes the units (one on an item inscribed ``!k``/``!*`` raises the game's
confirmation, which the simulation reports as a stuck prompt), a drop outside a store
(``d<item><count>\r``, ``TownVisit.drop``: a wand's charges split, a shop entrance's drop on a
neighbouring grid) lies on the board's grid until ``g`` or a step onto it picks it up (a wand onto
a pack wand it stacks with), and eating a wand's charge (``E``) leaves the wand.  Stacks of a potion, scroll, food
or spell book kind merge (object_similar for an aware, unenchanted kind); the pack
holds 23 stacks and the Home ``capacity``: an acquisition past them is refused and recorded.
A take or purchase of a kind the visit's weight relief sold (a ``town:overweight-surplus-sold``
decision) raises ``SaleReacquired`` (the machine check that the relief and a buyer do not disagree
about one kind in one visit; ``sold`` may be seeded with the kinds a recorded visit's relief sold
before the simulation starts).  Other sales (a full Home's errand that takes a stack out to sell it
again) are not the relief's trim and are not checked.

Each key is acknowledged as the recorded replays acknowledge it (``confirm_key_posted`` and the
staged prompt chain), the live CLI's rewrites applied (replay_town_arrival.cli_driver).  The town
has no monster (DECLARED); the speed and the turn advance are constructed (10 game turns a key).

``disturbed_travel``: a monster the player senses keeps moving, so the game's travel stops after
every step (DECLARED CONSTRUCTED from core/disturbance.cpp:46-63 and
monster-floor/monster-move.cpp:457-463: a sensed hostile of a race never killed disturbs the travel
on its every move; n1-b life-437 2026-12-08 15:47).  A travel then moves one step of a shortest
8-way route to its entrance over the board's enterable grids, and a travel sent while the last one's
goal is unreached shows the game's 「トラベルを継続しますか？」 (cmd-travel.cpp decide_travel_goal; the
key's ``n`` declines it).  The sensed monsters of the first board stay on every board.

``residence`` counts the visit's decisions as the live CLI's town-residence net counts them
(cli ``_town_walk_advanced`` and ``_advance_town_residence_streak``, TOWN_RESIDENCE_STOP_LIMIT):
the machine check that a cut-up walk costs the net what a whole one costs.
"""
import contextlib
import copy
import io
import json
import re

from hengbot.item_identity import memory_identity_of_signature
from hengbot.model import SPELLBOOK_TVALS, Position, parse_snapshot
from hengbot.policy import staged_prompt_chain_matches
from hengbot.policy_constants import (
    EQUIPMENT_SLOT_KEY, PACK_CAPACITY, STORE_HOME, TOWN_TRAVEL_STORE_SYMBOLS,
)
from hengbot.town_hold import decision_reach

LETTERS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"
DIRECTIONS = {"1": (1, -1), "2": (1, 0), "3": (1, 1), "4": (0, -1),
              "6": (0, 1), "7": (-1, -1), "8": (-1, 0), "9": (-1, 1)}
# Scrolls, potions, food; the spell books (item-entity.cpp is_similar_part's default: known).
MERGING_TVALS = frozenset({70, 75, 80}) | SPELLBOOK_TVALS
WORD_OF_RECALL = (70, 11)
TVAL_WAND = 65
# The slot a kind fills alone (object/object-info.cpp wield_slot): bow, boots, gloves, helm,
# crown, cloak, the three armours, light, amulet.
# The hand weapons (do_cmd_wield's DIGGING, HAFTED, POLEARM, SWORD).
WEAPON_TVALS = frozenset({20, 21, 22, 23})
TVAL_SHIELD, TVAL_RING = 34, 45
SINGLE_SLOTS = {19: "bow", 30: "feet", 31: "arms", 32: "head", 33: "head", 35: "outer",
                36: "body", 37: "body", 38: "body", 39: "light", 40: "neck"}


class UnknownKey(AssertionError):
    pass


class SaleReacquired(AssertionError):
    """The visit took or bought back a kind its weight relief had sold (the machine check of the
    one-visit rule: the relief's sale trims the demand, so no kind goes pack -> store -> pack in one
    town visit, n1-b life-437 2026-12-08 04:13 town:blocked:overweight-surplus-rebuy-loop).  A kind is its remembered identity
    (item_identity ``memory_identity_of_signature``: an inscription or a discount aside)."""


# The game's question when a travel is sent before the last one reached its goal (cmd-travel.cpp).
TRAVEL_CONTINUE_PROMPT = "トラベルを継続しますか？[y/n]"

# The weight relief's sale decisions (policy_home ``_overweight_surplus_sale_key``).
RELIEF_SALE = "town:overweight-surplus-sold"


def sold_kind(name, tval, sval):
    return memory_identity_of_signature((name, tval, sval))


def post(policy, key):
    if key:
        policy.confirm_key_posted(key)
        chain = policy.peek_staged_prompt_chain()
        if chain is not None and staged_prompt_chain_matches(chain, key):
            policy.commit_staged_prompt_chain({"outcome": "released", "posted": key})


def _kind(item):
    # An unaware item's row carries no sval (its flavour only); it merges with nothing (_merges).
    return item["tval"], item.get("sval")


def _set_charges(item, charges):
    """A wand stack's charges (its pval is the stack's total) and the name that shows them."""
    item["charges"] = item["pval"] = charges
    item["name"] = re.sub(r"\(\d+回分\)", f"({charges}回分)", item["name"])


def _wand_merges(left, right):
    """object_similar for two wands (system/item/item-entity.cpp:1047-1052, the inscriptions as in
    ``_merges``): the same known kind; the charges add."""
    inscriptions = (left.get("inscription") or "", right.get("inscription") or "")
    return (left["tval"] == right["tval"] == TVAL_WAND and _kind(left) == _kind(right)
            and left.get("known") and right.get("known")
            and (not all(inscriptions) or inscriptions[0] == inscriptions[1])
            and left["count"] + right["count"] <= 99)


def _merges(left, right):
    """object_similar for these kinds: the same aware kind, the inscriptions pile (equal, or one
    uninscribed: item-entity.cpp:1146-1152 with stack_force_notes), the total at most 99
    (item-entity.cpp:996-998)."""
    inscriptions = (left.get("inscription") or "", right.get("inscription") or "")
    return (left["tval"] in MERGING_TVALS and _kind(left) == _kind(right)
            and left.get("aware") and right.get("aware")
            and (not all(inscriptions) or inscriptions[0] == inscriptions[1])
            and left["count"] + right["count"] <= 99)


class TownVisit:
    def __init__(self, policy, raw, *, pages, shelf, home_answer, driver, scratch, sale_price=None,
                 disturbed_travel=False):
        self.policy, self.raw, self.driver = policy, copy.deepcopy(raw), driver
        self.disturbed_travel = disturbed_travel
        # The sensed monsters that keep disturbing the travel (``disturbed_travel``).
        self.sensed = copy.deepcopy(raw.get("detected_monsters") or []) if disturbed_travel else []
        # The goal of a travel the disturbance stopped short of it (Travel::get_goal).
        self.travel_goal = None
        self.board = None
        # The live CLI's town-residence net over this visit.
        self.residence, self.residence_best = 0, None
        # ``sale_price(item) -> gold per unit`` pays a sale (DECLARED CONSTRUCTED by the caller);
        # None: a sale pays nothing (the stores' purchase price is not modelled).
        self.sale_price = sale_price
        self.ledger = scratch / "knowledge.jsonl"
        self.pages = {int(store): copy.deepcopy(page) for store, page in pages.items()}
        self.shelf = [{key: value for key, value in item.items() if key not in ("slot", "letter")}
                      for item in shelf]
        self.home_answer = copy.deepcopy(home_answer)
        self.cells = {(cell["y"], cell["x"]): cell["s"]
                      for cell in self.raw["grid_map"]["cells"] if "s" in cell}
        self.entrance = {}
        for cell, store in sorted(self.cells.items()):
            self.entrance.setdefault(store, cell)
        self.capacity = 240
        self.page_size = 52
        # The objects dropped on the town floor this visit: (y, x) -> [item].
        self.floor = {}
        self.events, self.refusals, self.rows = [], [], []
        # The kinds this visit's weight relief sold (``SaleReacquired``).
        self.sold = set()
        cache = getattr(policy, "_skill_exp_cache", None)
        self.skills = (None if cache is None else
                       (cache[0], cache[1], getattr(policy, "_skill_exp_at_max", (False, False))))
        self._quiet(self.raw)

    # ------------------------------------------------------------ the loop
    def _quiet(self, raw):
        raw["visible_monsters"] = []
        raw["detected_monsters"] = copy.deepcopy(self.sensed)
        raw["messages"] = []

    def decide(self):
        policy = self.policy
        policy._periodic_dump_requested = policy._periodic_save_requested = False
        board = policy.with_known_skill_exp(
            parse_snapshot(copy.deepcopy(self.raw), policy._monrace_knowledge))
        policy.observe_store_screen(board.store is not None)
        self.driver.visit_before = copy.copy(policy._store_visit)
        with contextlib.redirect_stdout(io.StringIO()):
            key = self.driver(policy, board, policy.choose_key(board))
        self.rows.append((key, policy.last_reason))
        self.board = board
        if key:
            self.count_residence(board)
        return board, key

    def count_residence(self, board):
        """The decision as the live CLI's town-residence net counts it (cli.py main loop: a
        decision without a key returns before the net)."""
        from hengbot.cli import _advance_town_residence_streak, _town_walk_advanced
        advanced, self.residence_best = _town_walk_advanced(
            decision_reach(self.policy), self.residence_best)
        self.residence = _advance_town_residence_streak(
            self.residence, board.floor_key, board.floor_key, advanced)

    def run(self, limit):
        """Decide and answer until the recall is read (True) or ``limit`` decisions (False)."""
        for _ in range(limit):
            _board, key = self.decide()
            if self.raw["player"]["recalling"]:
                return True
            if not key:
                continue
            following = self.reply(key)
            post(self.policy, key)
            self.raw = following
            if key.startswith("~9"):
                self.consume_home_answer()
            if key.startswith("~f"):
                self.consume_skill_answer()
        return False

    # ------------------------------------------------------------ answers
    def home_page(self, number=0):
        items = copy.deepcopy(self.shelf[number * self.page_size:(number + 1) * self.page_size])
        for index, item in enumerate(items):
            item["letter"] = LETTERS[index]
        return dict(store_type=STORE_HOME, page_size=self.page_size, capacity=self.capacity,
                    page_top=number * self.page_size, stock_num=len(self.shelf), items=items)

    def page(self, store, number=0):
        if store == STORE_HOME:
            return self.home_page(number)
        page = copy.deepcopy(self.pages.get(store) or dict(
            store_type=store, page_size=self.page_size, page_top=0, stock_num=0, items=[],
            max_cost=30000, owner_name="", owner_race="", store_name=""))
        # DECLARED: a store shows its recorded first page only (the Black Market's 197 wares
        # were recorded on page 0 alone).
        page["stock_num"] = len(page["items"])
        return page

    def consume_home_answer(self):
        from hengbot.cli import _consume_response_sequence
        answer = copy.deepcopy(self.home_answer)
        answer["turn"] = self.raw["turn"]
        answer["knowledge"]["items"] = [dict(item, slot=LETTERS[index % 52])
                                        for index, item in enumerate(self.shelf)]
        _consume_response_sequence([json.dumps(answer, ensure_ascii=False) + "\n"], self.policy,
                                   lambda _key: True, self.policy._monrace_knowledge,
                                   parse_snapshots=False, knowledge_ledger_path=self.ledger)

    def consume_skill_answer(self):
        """``~f``: the skill list (two-weapon and shield exp) as the policy last read it
        (DECLARED: the values of its cache at the start; a visit gains no skill)."""
        if self.skills is None:
            raise UnknownKey(("~f", "no skill list read before the visit", self.policy.last_reason))
        two_weapon, shield, at_max = self.skills
        self.policy.consume_skill_knowledge({
            "knowledge": {"skills": [{"id": 1, "exp": two_weapon, "at_max": at_max[0]},
                                     {"id": 3, "exp": shield, "at_max": at_max[1]}]},
            "player": {"level": self.raw["player"]["level"]}})

    def relabel(self, raw):
        for index, item in enumerate(raw["inventory"]):
            item["slot"] = LETTERS[index]

    def _into_pack(self, raw, item, count, source):
        moved = {key: value for key, value in item.items() if key not in ("letter", "price", "slot")}
        moved["count"] = count
        stack = next((it for it in raw["inventory"] if _merges(it, moved)), None)
        if stack is not None:
            stack["count"] += count
            stack["inscription"] = stack.get("inscription") or moved.get("inscription", "")
        elif len(raw["inventory"]) >= PACK_CAPACITY:
            self.refusals.append(("pack-full", source, item["name"]))
            return False
        else:
            raw["inventory"].append(moved)
        self.relabel(raw)
        return True

    def _into_home(self, item, count):
        moved = {key: value for key, value in item.items() if key not in ("letter", "price", "slot")}
        moved["count"] = count
        stack = next((it for it in self.shelf if _merges(it, moved)), None)
        if stack is not None:
            stack["count"] += count
            stack["inscription"] = stack.get("inscription") or moved.get("inscription", "")
        elif len(self.shelf) >= self.capacity:
            self.refusals.append(("home-full", "deposit", item["name"]))
            return False
        else:
            self.shelf.append(moved)
        return True

    def _show_floor(self, raw, cell):
        """The board's grid of ``cell`` with its floor objects (``o`` the count, ``t`` the tvals)."""
        grid = next((it for it in raw["grid_map"]["cells"] if (it["y"], it["x"]) == cell), None)
        if grid is None:
            grid = {"y": cell[0], "x": cell[1]}
            raw["grid_map"]["cells"].append(grid)
        objects = self.floor.get(cell) or []
        grid.pop("o", None)
        grid.pop("t", None)
        if objects:
            grid["o"] = len(objects)
            grid["t"] = sorted({item["tval"] for item in objects})

    def drop(self, raw, here, selector, count):
        """``d<item><count>``: ``count`` of the pack stack onto the floor; a wand's charges split
        (object/object-stack.cpp:36-38: the dropped part takes ``pval * amt / number``).  A shop
        entrance holds no object (drop_near, floor/floor-object.cpp:329-420): the drop lands on the
        first neighbouring enterable grid that is no entrance (DECLARED CONSTRUCTED: the order of
        ``DIRECTIONS``; the recording's drops off the Magic shop and the Home landed south and east)."""
        item = self._pack_item(raw, selector)
        piece = {key: value for key, value in item.items() if key not in ("letter", "slot")}
        piece["count"] = count
        if item["tval"] == TVAL_WAND:
            part = item["pval"] * count // item["count"]
            _set_charges(piece, part)
            _set_charges(item, item["pval"] - part)
        self._take_out(raw, item, count)
        cell = here
        if here in self.cells:
            board = self.board
            cell = next((step for step in ((here[0] + dy, here[1] + dx)
                                           for dy, dx in DIRECTIONS.values())
                         if step not in self.cells and board is not None
                         and (grid := board.grid_at(Position(*step))) is not None
                         and grid.enterable), None)
            if cell is None:
                raise UnknownKey(("drop-nowhere", selector, self.policy.last_reason))
        self.floor.setdefault(cell, []).append(piece)
        self._show_floor(raw, cell)
        self.events.append(("drop", piece["name"], count, cell))

    def pick_up(self, raw, cell):
        """``g`` (or a step onto them): the floor objects of ``cell`` into the pack, a wand onto a
        pack wand it stacks with (``_wand_merges``)."""
        for piece in self.floor.pop(cell, []):
            stack = next((it for it in raw["inventory"] if _wand_merges(it, piece)), None)
            if stack is not None:
                stack["count"] += piece["count"]
                _set_charges(stack, stack["pval"] + piece["pval"])
                stack["inscription"] = stack.get("inscription") or piece.get("inscription", "")
                self.relabel(raw)
            elif not self._into_pack(raw, piece, piece["count"], "pickup"):
                self.floor.setdefault(cell, []).append(piece)
                continue
            self.events.append(("pickup", piece["name"], piece["count"]))
        self._show_floor(raw, cell)

    def _check_not_sold(self, ware, source):
        """``SaleReacquired`` when this visit's weight relief sold ``ware``'s kind earlier."""
        kind = sold_kind(ware["name"], ware["tval"], ware["sval"])
        if kind in self.sold:
            raise SaleReacquired((source, kind, self.policy.last_reason, self.events))

    def _pack_item(self, raw, selector):
        if selector.isdigit():
            return next(it for it in raw["inventory"] if f"@{selector}" in it.get("inscription", "")
                        or re.search(rf"@\w*{selector}", it.get("inscription", "")))
        return next(it for it in raw["inventory"] if it["slot"] == selector)

    def _take_out(self, raw, item, count):
        item["count"] -= count
        raw["inventory"] = [it for it in raw["inventory"] if it["count"] > 0]
        self.relabel(raw)

    def wear(self, raw, command, selector, answer=""):
        """``w`` a pack item into its one slot (the worn piece there to the pack), ``t`` a slot's
        piece to the pack.  DECLARED CONSTRUCTED: the slots one kind fills alone
        (``SINGLE_SLOTS``), a ring into the finger its prompt's answer names (cmd-equipment.cpp
        :200-218, ``(`` the main one, ``)`` the other) and the two hands' weapons
        (``_wield_weapon``), a shield beside one weapon (``_shield_slot``); a
        weight is not modelled."""
        if command == "w":
            item = self._pack_item(raw, selector)
            if item["tval"] in WEAPON_TVALS:
                self._wield_weapon(raw, item, answer)
                return
            slot = SINGLE_SLOTS.get(item["tval"])
            if item["tval"] == TVAL_RING:
                slot, answer = {"(": "main_ring", ")": "sub_ring"}.get(answer), ""
            elif item["tval"] == TVAL_SHIELD:
                slot = self._shield_slot(raw)
            if slot is None or answer:
                raise UnknownKey((command + selector + answer, item["name"],
                                  self.policy.last_reason))
            self._take_out(raw, item, 1)
            worn = next((it for it in raw["equipment"] if it.get("slot") == slot), None)
            if worn is not None:
                raw["equipment"].remove(worn)
                self._into_pack(raw, worn, 1, "wield-swap")
            raw["equipment"].append(dict(item, slot=slot, count=1))
            self.events.append(("wield", item["name"], slot))
            self._reflect_worn_abilities(raw, item, worn)
            return
        if answer:
            raise UnknownKey((command + selector + answer, self.policy.last_reason))
        slot = next(name for name, key in EQUIPMENT_SLOT_KEY.items() if key == selector)
        worn = next(it for it in raw["equipment"] if it.get("slot") == slot)
        raw["equipment"].remove(worn)
        self._into_pack(raw, worn, 1, "takeoff")
        self.events.append(("takeoff", worn["name"], slot))
        self._verify_equip_slot(raw, slot)
        self._reflect_worn_abilities(raw, None, worn)

    # Off by default: the boards keep the recorded player's abilities.
    reflect_worn_abilities = False

    def _reflect_worn_abilities(self, raw, added, removed):
        """With ``reflect_worn_abilities``: the player's ``equipment`` source of an object ability
        (ability_sources ``ability_flag``) follows a wield or take-off -- set by the worn piece's
        known flag, cleared when the removed piece's flag is on no worn piece.  DECLARED
        CONSTRUCTED: only the known flags of the moved pieces are read."""
        if not self.reflect_worn_abilities:
            return
        from hengbot.ability_sources import object_ability_flags

        worn_flags = {flag for it in raw["equipment"] for flag in it.get("known_flags", ())}
        sources = raw["player"].setdefault("ability_sources", {})
        for ability, flag in object_ability_flags().items():
            if added is not None and flag in added.get("known_flags", ()):
                sources.setdefault(ability, {"equipment": False, "permanent": False,
                                             "temporary": False})["equipment"] = True
            elif (removed is not None and flag in removed.get("known_flags", ())
                  and flag not in worn_flags and ability in sources):
                sources[ability]["equipment"] = False
        self._reflect_worn_stats(raw)

    def _reflect_worn_stats(self, raw):
        """The displayed stats and max HP follow the worn pieces' stat pvals, as the game's
        calc_bonuses recomputes them (player-status.cpp: ``modify_stat_value`` of the natural stat
        by the race/class/equipment adjustment; the CON HP bonus).  DECLARED CONSTRUCTED: the
        natural stats and intrinsic adjustments are the policy's calibration of the recorded
        character sheet, read before the policy sees the new board; a timed effect is not
        modelled beyond ``tsuyoshi``."""
        from hengbot.warrior_equipment_evaluator import modify_stat_value
        from hengbot.warrior_loadout_evaluator import constitution_hp_bonus

        calibration = getattr(self.policy, "_character_calibration", None)
        if calibration is None or getattr(calibration, "schema_version", None) != 2:
            return
        player = raw["player"]
        effects = set(player.get("status_bar") or ())
        stats = player["stats"]
        before_con = stats["con"]["use"]
        for index, name in enumerate(("str", "int", "wis", "dex", "con", "chr")):
            row = stats[name]
            if row.get("drained") or row["use"] != row["top"]:
                continue   # a drained stat's use is not its top: not modelled, left as recorded
            pval = sum(it.get("pval", 0) for it in raw["equipment"]
                       if index in it.get("known_flags", ()))
            boost = 4 if "tsuyoshi" in effects and index in (0, 4) else 0
            use = modify_stat_value(calibration.natural_stats[index],
                                    calibration.intrinsic_adjustments[index] + pval + boost)
            # player-status.cpp calc_bonuses: the stat index of the used value.
            row.update(use=use, top=use,
                       index=use - 3 if use <= 18 else 15 + (use - 18) // 10 if use <= 237 else 37)
        level = player["level"]
        player["max_hp"] += (constitution_hp_bonus(stats["con"]["use"], level)
                             - constitution_hp_bonus(before_con, level))
        player["hp"] = min(player["hp"], player["max_hp"])

    @staticmethod
    def _worn(raw, slot):
        return next((it for it in raw["equipment"] if it.get("slot") == slot), None)

    def _shield_slot(self, raw):
        """The hand a shield goes to without a prompt (object-info.cpp ``wield_slot``, the
        SHIELD case of cmd-equipment.cpp do_cmd_wield): the one that holds no weapon; None (not
        modelled) when both hold one or neither does."""
        armed = {slot: (self._worn(raw, slot) or {}).get("tval") in WEAPON_TVALS
                 for slot in ("main_hand", "sub_hand")}
        if armed["main_hand"] == armed["sub_hand"]:
            return None
        return "sub_hand" if armed["main_hand"] else "main_hand"

    def _verify_equip_slot(self, raw, slot):
        """The hand left empty by a take-off (do_cmd_takeoff -> verify_equip_slot,
        cmd-item/cmd-equipment.cpp:394-395, action/weapon-shield.cpp:23-80): an emptied main hand
        takes the sub hand's uncursed weapon; an emptied sub hand takes a main hand's uncursed
        piece that is no weapon."""
        main, sub = self._worn(raw, "main_hand"), self._worn(raw, "sub_hand")
        if slot == "main_hand" and main is None and sub is not None \
                and sub["tval"] in WEAPON_TVALS and not sub.get("is_cursed"):
            sub["slot"] = "main_hand"
            self.events.append(("shift", sub["name"], "main_hand"))
        elif slot == "sub_hand" and sub is None and main is not None \
                and main["tval"] not in WEAPON_TVALS and not main.get("is_cursed"):
            main["slot"] = "sub_hand"
            self.events.append(("shift", main["name"], "sub_hand"))

    def _wield_weapon(self, raw, item, answer):
        """A hand weapon (do_cmd_wield, cmd-item/cmd-equipment.cpp:138-199, 224-290, wield_slot
        object/object-info.cpp:41-56): the main hand when it is empty or both are held, else the
        sub hand after 「二刀流で戦いますか？」 (``y``; ``n`` the main hand); an empty main hand
        beside a sub-hand weapon asks the same (``n`` the sub hand); both hands held ask which
        (``a``/``b``).  A cursed occupant refuses the wield."""
        main, sub = self._worn(raw, "main_hand"), self._worn(raw, "sub_hand")
        slot = "main_hand" if main is None or sub is not None else "sub_hand"
        switch = None
        if slot == "sub_hand":
            if answer not in ("y", "n"):
                raise UnknownKey(("dual-wield-prompt", item["name"], answer, self.policy.last_reason))
            slot = "sub_hand" if answer == "y" else "main_hand"
        elif main is None and sub is not None and sub["tval"] in WEAPON_TVALS:
            if answer not in ("y", "n"):
                raise UnknownKey(("dual-wield-prompt", item["name"], answer, self.policy.last_reason))
            slot = "main_hand" if answer == "y" else "sub_hand"
        elif main is not None and sub is not None:
            chosen = {EQUIPMENT_SLOT_KEY["main_hand"]: "main_hand",
                      EQUIPMENT_SLOT_KEY["sub_hand"]: "sub_hand"}.get(answer)
            if chosen is None:
                raise UnknownKey(("hand-prompt", item["name"], answer, self.policy.last_reason))
            slot = chosen
            if slot == "sub_hand" and main["tval"] not in WEAPON_TVALS:
                switch = "main_hand"
        elif answer:
            raise UnknownKey(("no-prompt", item["name"], answer, self.policy.last_reason))
        occupant = self._worn(raw, slot)
        if occupant is not None and occupant.get("is_cursed"):
            self.refusals.append(("cursed-hand", slot, item["name"]))
            return
        if switch is not None and not self._worn(raw, switch).get("is_cursed"):
            # need_switch_wielding: the two hands' pieces swap, the wield goes to the other.
            occupant["slot"], self._worn(raw, switch)["slot"] = switch, slot
            slot = switch
            occupant = self._worn(raw, slot)
        self._take_out(raw, item, 1)
        if occupant is not None:
            raw["equipment"].remove(occupant)
            self._into_pack(raw, occupant, 1, "wield-swap")
        raw["equipment"].append(dict(item, slot=slot, count=1))
        self.events.append(("wield", item["name"], slot))
        self._reflect_worn_abilities(raw, item, occupant)

    def store_ops(self, raw, store, body, page_number=0):
        """The in-store commands of ``body`` (one key may hold several) from the shown page
        ``page_number``; the page shown after them.  The Home's ``' '`` shows the next page, the
        first after the last (store.cpp ``store_process_command``: ``store_top`` back to 0)."""
        rest = body
        while rest:
            if rest[0] == " ":
                page_number += 1
                if store == STORE_HOME and page_number * self.page_size >= len(self.shelf):
                    page_number = 0
                rest = rest[1:]
                continue
            if rest[0] in "\x1b\r":
                rest = rest[1:]
                continue
            # A wield's prompt answer (the dual-wield question's ``y``/``n``) follows its selector
            # inside a store as outside (``reply``'s ``([wt])([a-zA-Z])([a-zA-Z]?)``).
            wear = re.match(r"(w)([a-zA-Z])([yn()]?)|(t)([a-zA-Z])()", rest)
            if wear:
                groups = wear.groups()
                self.wear(raw, *(groups[:3] if groups[0] else groups[3:]))
                rest = rest[wear.end():]
                continue
            match = re.match(r"([dps])([a-zA-Z0-9])(?:(\d+)\r)?(\r?y?)", rest)
            inscribe = re.match(r"\{([a-zA-Z])([^\r]*)\r", rest)
            if inscribe:
                item = self._pack_item(raw, inscribe.group(1))
                item["inscription"] = inscribe.group(2)
                rest = rest[inscribe.end():]
                continue
            if not match:
                raise UnknownKey((body, rest, self.policy.last_reason))
            command, selector, quantity, _confirm = match.groups()
            rest = rest[match.end():]
            if store == STORE_HOME and command == "d":
                item = self._pack_item(raw, selector)
                count = int(quantity or item["count"])
                if self._into_home(item, count):
                    self._take_out(raw, item, count)
                    self.events.append(("deposit", item["name"], count))
            elif store == STORE_HOME and command == "p":
                index = page_number * self.page_size + LETTERS.index(selector)
                ware = self.shelf[index]
                count = int(quantity or 1)
                self._check_not_sold(ware, "withdraw")
                if self._into_pack(raw, ware, count, "home-take"):
                    ware["count"] -= count
                    self.shelf = [it for it in self.shelf if it["count"] > 0]
                    self.events.append(("withdraw", ware["name"], count))
            elif command == "p":
                shelf = self.pages[store]["items"]
                ware = next(it for it in shelf if it["letter"] == selector)
                count = int(quantity or 1)
                self._check_not_sold(ware, f"buy:{store}")
                if self._into_pack(raw, ware, count, f"buy:{store}"):
                    raw["player"]["gold"] -= ware["price"] * count
                    ware["count"] -= count
                    self.pages[store]["items"] = [it for it in shelf if it["count"] > 0]
                    for index, item in enumerate(self.pages[store]["items"]):
                        item["letter"] = LETTERS[index]
                    self.events.append(("buy", store, ware["name"], count))
            else:  # a sale (d or s outside the Home)
                item = self._pack_item(raw, selector)
                count = int(quantity or 1)
                if self.sale_price is not None:
                    raw["player"]["gold"] += self.sale_price(item) * count
                self._take_out(raw, item, count)
                self.events.append(("sell", store, item["name"], count))
                if str(self.policy.last_reason).startswith(RELIEF_SALE):
                    self.sold.add(sold_kind(item["name"], item["tval"], item["sval"]))
        if store == STORE_HOME and page_number * self.page_size >= len(self.shelf):
            page_number = 0
        return page_number

    def route_step(self, here, goal):
        """The first step of a shortest 8-way route from ``here`` to ``goal`` over the enterable
        grids of the board the key was decided on and, off its window (a town at night shows the
        lit grids only), the floors and doors the policy knows (``here`` when there is none)."""
        board, start, end = self.board, Position(*here), Position(*goal)
        policy = self.policy
        remembered = (policy._floor_t | policy._door_t
                      | policy._remembered_floor_t | policy._remembered_door_t)
        previous, frontier = {start: None}, [start]
        while frontier and end not in previous:
            following = []
            for cell in frontier:
                for dy, dx in DIRECTIONS.values():
                    step = Position(cell.y + dy, cell.x + dx)
                    grid = board.grid_at(step)
                    walkable = (grid.enterable if grid is not None
                                else (step.y, step.x) in remembered)
                    if step in previous or (step != end and not walkable):
                        continue
                    previous[step] = cell
                    following.append(step)
            frontier = following
        if end not in previous:
            return here
        cell = end
        while previous[cell] != start:
            cell = previous[cell]
        return cell.y, cell.x

    def disturbed_step(self, following, here, entrance, store):
        """A travel the sensed monster stops after one step (``disturbed_travel``)."""
        if self.travel_goal is not None and self.travel_goal != here:
            following["messages"] = [TRAVEL_CONTINUE_PROMPT]
        cell = self.route_step(here, entrance)
        following["player"]["y"], following["player"]["x"] = cell
        if cell == entrance:
            self.travel_goal = None
            following["store"] = self.page(store)
        else:
            self.travel_goal = entrance
        return following

    def reply(self, key):
        raw = self.raw
        following = copy.deepcopy(raw)
        following["turn"] += 10
        self._quiet(following)
        here = (raw["player"]["y"], raw["player"]["x"])
        store = raw.get("store")
        body = key
        travel = re.match(r"\x1b?`n(.)\.", key)
        if travel and travel.group(1) in TOWN_TRAVEL_STORE_SYMBOLS:
            target = TOWN_TRAVEL_STORE_SYMBOLS.index(travel.group(1))
            if self.disturbed_travel:
                return self.disturbed_step(following, here, self.entrance[target], target)
            following["player"]["y"], following["player"]["x"] = self.entrance[target]
            following["store"] = self.page(target)
            return following
        walk = re.fullmatch(r"\x1b?`n([1-46-9]+)\.", key)
        if walk:
            # A travel along its path of steps: the walk ends on its last grid (the first one
            # when the travel is disturbed).
            y, x = here
            for step in walk.group(1)[:1] if self.disturbed_travel else walk.group(1):
                dy, dx = DIRECTIONS[step]
                y, x = y + dy, x + dx
            following["player"]["y"], following["player"]["x"] = y, x
            if (y, x) in self.cells:
                following["store"] = self.page(self.cells[(y, x)])
            return following
        if key.startswith("~") or key.startswith("Cf"):
            # The knowledge menus (~9 the Home list, ~f the skills) and the character sheet's
            # file dump (DECLARED: no dump file written): no game time, no move.
            following["turn"] = raw["turn"]
            return following
        if store is not None:
            if key == "\x1b":
                following["store"] = None
                return following
            store_type = store["store_type"]
            shown = (store.get("page_top") or 0) // self.page_size
            shown = self.store_ops(following, store_type, body, shown)
            following["store"] = None if key.endswith("\x1b") else self.page(store_type, shown)
            return following
        if key.startswith("5") and here in self.cells:
            store_type = self.cells[here]
            if len(key) == 1:
                following["store"] = self.page(store_type)
                return following
            shown = self.store_ops(following, store_type, key[1:])
            following["store"] = None if key.endswith("\x1b") else self.page(store_type, shown)
            return following
        if key in DIRECTIONS:
            dy, dx = DIRECTIONS[key]
            cell = (here[0] + dy, here[1] + dx)
            following["player"]["y"], following["player"]["x"] = cell
            if cell in self.cells:
                following["store"] = self.page(self.cells[cell])
            elif self.floor.get(cell):
                # A step onto a floor object picks it up (the recorded always_pickup: n1-d
                # life-008 2026-12-11 20:18:00, seek-loot's step onto the dropped wand answered
                # 「1本拾って、15本の 謎の魔法棒 ... を持っている。」).
                self.pick_up(following, cell)
            return following
        drop = re.fullmatch(r"d([a-zA-Z])(\d+)\r", key)
        if drop:
            self.drop(following, here, drop.group(1), int(drop.group(2)))
            return following
        if key == "g":
            self.pick_up(following, here)
            return following
        if key in ("5", "\x1b"):
            return following
        inscribe = re.fullmatch(r"\{([a-zA-Z])([^\r]*)\r", key)
        if inscribe:
            # An inscription outside a store (the pack item's): no game time.
            following["turn"] = raw["turn"]
            self._pack_item(following, inscribe.group(1))["inscription"] = inscribe.group(2)
            self.events.append(("inscribe", inscribe.group(1), inscribe.group(2)))
            return following
        wear = re.fullmatch(r"([wt])([a-zA-Z])([a-zA-Z()]?)", key)
        if wear:
            self.wear(following, *wear.groups())
            return following
        rest = re.fullmatch(r"R(\d+|&)\r", key)
        if rest:
            # DECLARED: a rest passes its player turns at normal speed (10 game turns each, '&'
            # one turn) and recovers nothing else the board shows (no recharge modelled).
            turns = int(rest.group(1)) if rest.group(1) != "&" else 1
            following["turn"] = raw["turn"] + 10 * turns
            self.events.append(("rest", turns))
            return following
        read = re.match(r"r([a-z])([a-z]?)", key)
        if read:
            scroll = next(it for it in following["inventory"] if it["slot"] == read.group(1))
            self._take_out(following, scroll, 1)
            if _kind(scroll) == WORD_OF_RECALL:
                # A read while the recall is active cancels it (recall_activate, spell-kind/
                # spells-world.cpp: 「張りつめた大気が流れ去った...」); else the dungeon menu's
                # letter (choose_dungeon: the entered dungeons in order) is the recall's.
                following["player"]["recalling"] = not raw["player"]["recalling"]
                progress = following.get("progress") or {}
                entered = progress.get("entered_dungeon_ids") or []
                choice = ord(read.group(2)) - ord("a") if read.group(2) else -1
                if following["player"]["recalling"] and 0 <= choice < len(entered):
                    progress["recall_dungeon_id"] = entered[choice]
            self.events.append(("read", scroll["name"]))
            return following
        destroy = re.fullmatch(r"0(\d+)k([a-zA-Z])", key)
        if destroy:
            # The force-mode destroy (cmd-destroy.cpp: ``0<count>`` primes command_arg, no
            # confirmation, no quantity prompt).  An inscription ``!k`` or ``!*`` still asks
            # 「本当に...ですか?」 (get_item_allow): no key here answers it, so it is a stuck prompt.
            item = self._pack_item(following, destroy.group(2))
            if re.search(r"!(k|\*)", item.get("inscription", "")):
                raise UnknownKey(("stuck-confirm", key, item["name"], self.policy.last_reason))
            self._take_out(following, item, int(destroy.group(1)))
            self.events.append(("destroy", item["name"], int(destroy.group(1))))
            return following
        cast = re.fullmatch(r"m[a-z][a-z]([a-z])", key)
        if cast and (self.policy.last_reason or "").startswith("identify:"):
            # An identification spell on a pack item (DECLARED CONSTRUCTED: the item becomes fully
            # known under its shown name; no MP is spent and no flag is revealed).
            item = self._pack_item(following, cast.group(1))
            item["known"] = item["fully_known"] = True
            self.events.append(("identify", item["name"]))
            return following
        refill = re.fullmatch(r"\\?F([a-z])", key)
        if refill:
            # A flask poured into the worn lantern (cmd-refill.cpp do_cmd_refill_lamp: one flask
            # used, the fuel clamped to FUEL_LAMP with 「ランプの油は一杯だ。」).  DECLARED: the
            # lantern is reported full (the fuel of an unidentified lantern is not modelled).
            flask = self._pack_item(following, refill.group(1))
            self._take_out(following, flask, 1)
            following["messages"] = ["ランプに油を注いだ。", "ランプの油は一杯だ。"]
            self.events.append(("refill", flask["name"]))
            return following
        use = re.match(r"([qE])([a-z])$", key)
        if use:
            item = next(it for it in following["inventory"] if it["slot"] == use.group(2))
            if use.group(1) == "E" and item["tval"] == TVAL_WAND:
                # A charge eaten (cmd-item/cmd-eat.cpp exe_eat_charge_of_magic_device): the wand
                # stays with one charge fewer.
                _set_charges(item, item["charges"] - 1)
                self.events.append(("eat-charge", item["name"]))
                return following
            self._take_out(following, item, 1)
            self.events.append(("use", item["name"]))
            return following
        raise UnknownKey((key, self.policy.last_reason, self.rows[-8:]))
