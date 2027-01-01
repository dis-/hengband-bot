"""The caster's books, study and spell list (realm_spells' bookkeeping; owner 2026-11-26).

Owner 2026-11-26 (verbatim): 「盗賊は魔法を使える。無視する戦略ならばそれも良いが、多少なり使うと
大きく助けになる。」

* Books (``retained_count``, the retention authority's ``RETENTION_BRANCH``): one copy of each
  stack of a book whose spells realm_spells casts (the four Sorcery books, [入門書] to [力の魔道書];
  the third and fourth since the supervisor 2026-11-27) is never shelved, sold or destroyed, so the
  carried one and one Home spare stay; the item_fate ``unused-book`` sale does not take them.
* Study (``study_key``): when the screen shows 「学習」 (the board's ``can_study``: new_spells above
  0, bot-json-output.cpp make_study_indicator_json), ``G`` + the book question's answer
  (realm_spells.book_letter) + the spell's letter of the first spell of
  ``realm_spells.LEARN_ORDER`` the shown list marks unknown, at or below the character's level,
  in a carried book.  do_cmd_study (cmd-action/cmd-spell.cpp:716-870) asks
  「どの本から学びますか?」 then 「(呪文:a-h, '*'で一覧, ESCで中断) どの呪文を学びますか?」 and prints
  「<name>の呪文を学んだ。」; it takes the player's turn.  Asked on a safe filler only (in town, or
  exploring with no hostile in sight or sensed: policy ``_periodic_filler_is_safe`` and
  ``_periodic_threat_present``), so 「学べる時にすぐ学ぶ」 never takes a fight's board.
* The list (``browse_key``): ``b`` + the book question's answer shows it (do_cmd_browse,
  cmd-spell.cpp:587: no game time) and the emitter writes it as a ``spell_list`` record, which
  cli hands to realm_spells.observe_list.  A cast and a study show it too.  Read at the head of a decision
  while a carried book's list is missing (``resume_read_key``: a restarted process, a new book;
  at most RESUME_READ_ATTEMPTS reads of a book, RESUME_RETRY_DECISIONS apart), and on a safe
  filler when the character's level differs from the list's or the spectator's list is older
  than the CLI's refresh interval (``periodic_key``, ``request_spell_list_refresh``).
"""

from __future__ import annotations

from hengbot import game_messages, realm_attack_spells, realm_spells
from hengbot.model import STORE_BLACK, STORE_BOOK, STORE_MAGIC
from hengbot.policy_constants import (
    CHARACTER_DUMP_MACRO, HOME_CHARACTER_DUMP_MACRO, SKILL_KNOWLEDGE_MACRO,
)

RETENTION_BRANCH = "realm-spell-book"
STUDY_REASON = "realm-spell:study"
BROWSE_REASON = "periodic:realm-spells"
RESUME_ATTEMPTS = "_realm_spell_resume_attempts"
# The books the spectator's wall-clock refresh latched (``request_spell_list_refresh``).
REFRESH_PENDING = "_realm_spell_refresh_pending"
# Bookkeeping keys that already took the board (Ctrl-S save, dumps, ~f), as me_powers_refresh's.
_BOOKKEEPING_KEYS = ("\x13", CHARACTER_DUMP_MACRO, HOME_CHARACTER_DUMP_MACRO,
                     SKILL_KNOWLEDGE_MACRO)
RESUME_READ_ATTEMPTS = 3
RESUME_RETRY_DECISIONS = 5


def is_cast_book(item) -> bool:
    """A book of a realm realm_spells casts (realm_spells.REALMS: Sorcery, Chaos) whose spells
    it reads; ``own_cast_book`` asks it of the character's own realm."""
    tval = getattr(item, "tval", None)
    realm = next((realm for realm in realm_spells.REALMS.values() if realm.book_tval == tval), None)
    return (realm is not None and item.sval in realm.cast_books
            and getattr(item, "aware", False) and getattr(item, "count", 0) > 0)


def own_cast_book(policy, snapshot, item) -> bool:
    """``is_cast_book`` of one of the character's realms (realm_spells.realms_of: a Warrior-Mage's
    Arcane and Chaos)."""
    return is_cast_book(item) and item.tval in {
        realm.book_tval for realm in realm_spells.realms_of(policy, snapshot)}


BOOKS_IN_REALM = realm_spells.SPELLS_IN_REALM // realm_spells.SPELLS_PER_BOOK


def _list_realm(policy, snapshot, key: int):
    """(realm, sval) of a kept list's key (realm_spells ``Spell.list_key``: + 4 for a realm2
    book), else (None, None)."""
    second = key >= BOOKS_IN_REALM
    realm = next((realm for realm in realm_spells.realms_of(policy, snapshot)
                  if realm.second == second), None)
    return (None, None) if realm is None else (realm, key % BOOKS_IN_REALM)


def list_key(realm, book: int) -> int:
    """The kept list's key of ``realm``'s ``book`` (sval)."""
    return book + (BOOKS_IN_REALM if realm.second else 0)


# The supervisor 2026-11-27: of the third and fourth books (no store sells them; IGNORE_ACID /
# ELEC / FIRE / COLD in BaseitemDefinitions ids 336-337, so only a thief takes one) a spare is
# kept besides the copy cast from: two copies between the pack and the Home.  The town's sale of a
# high-value book (policy_shop ``_find_book_sale``) and the Home's sweeps go through this retention,
# and no rule shelves a high-value book at Home, so a found second copy stays in the pack.
SPARE_BOOKS = (2, 3)
SPARE_COPIES = 2
# The Chaos realm (supervisor 2026-12-14): also [カオス秘術] (id 384 has no IGNORE_FIRE, so a fire
# attack burns it), the book of Word of Destruction, the Chaos Warrior's *Destruction* means.
SPARE_BOOKS_BY_TVAL = {realm_spells.SORCERY.book_tval: SPARE_BOOKS,
                       realm_spells.CHAOS.book_tval: (1, 2, 3),
                       # The Warrior-Mage's Arcane: [大秘術] holds its Teleport (the stores sell all
                       # four at random only).
                       realm_spells.ARCANE.book_tval: SPARE_BOOKS}


# The supervisor 2027-01-01 (n1-a life-550: a fire breath at 79F burned the only carried [カオス秘術],
# the means of the dive): the pack holds two copies of the book of the realm's *Destruction* spell
# while the Home has them.  Fire is rolled for each book of the stack (inventory/inventory-damage.cpp),
# they share a slot, and one weighs 3.0 lb (BaseitemDefinitions id 384).
MEANS_BOOK_COPIES = 2


def carry_copies(policy, snapshot, item) -> int:
    """The copies of the cast book ``item`` the pack holds when the Home has spares."""
    means = (item.tval, item.sval) == realm_spells.destruction_book(policy, snapshot)
    return MEANS_BOOK_COPIES if means else 1


def spare_take(snapshot, item) -> bool:
    """A take of the cast book ``item`` adds a spare to a carried copy.  It goes along with another
    take and asks for none of its own (policy_home ``_queue_home_catalogue_shortages``): on n1-a
    life-550's 2026-12-22 07:55 visit the spare alone took the Home page's answer, and the visit
    left without the *Identify* stack the full Home waited for."""
    return is_cast_book(item) and realm_spells.book_item(snapshot, item.sval, item.tval) is not None


def _home_count(policy, book: int, tval: int) -> int:
    return sum(stock.count for stock in (getattr(policy, "_home_knowledge_items", ()) or ())
               if is_cast_book(stock) and stock.tval == tval and stock.sval == book)


def retained_count(policy, snapshot, item) -> int:
    """One copy of each cast book of the character's realm is kept while the character casts
    (``own_cast_book``: owner 2026-12-07, the own realm's books are all protected); of a
    ``SPARE_BOOKS`` book, SPARE_COPIES between the pack and the Home; the pack's stack keeps the
    copies it is to hold (``carry_copies``) whatever the Home has."""
    if not own_cast_book(policy, snapshot, item):
        return 0
    if item.sval not in SPARE_BOOKS_BY_TVAL.get(item.tval, SPARE_BOOKS):
        return min(item.count, 1)
    carried = any(item is stack for stack in snapshot.inventory)
    elsewhere = (_home_count(policy, item.sval, item.tval) if carried
                 else sum(stack.count for stack in snapshot.inventory
                          if is_cast_book(stack) and stack.tval == item.tval
                          and stack.sval == item.sval))
    kept = carry_copies(policy, snapshot, item) if carried else 1
    return min(item.count, max(kept, SPARE_COPIES - elsewhere))


def own_book(policy, snapshot, item) -> bool:
    """A book of the character's own realm: a cast book while the character casts
    (``retained_count``'s), or a book of a realm the character sheet shows (policy
    ``_own_book_tvals``).  The weight's relief never sheds one (policy_home
    ``_overweight_surplus_candidates``, overweight_departure ``shed_candidates``): n1-a life-546
    2026-12-07 14:38 chose the spare 仙術の魔法書[入門書] {@ma!k} for destruction."""
    if getattr(item, "count", 0) <= 0:
        return False
    if own_cast_book(policy, snapshot, item):
        return True
    own = getattr(policy, "_own_book_tvals", None) or ()
    return getattr(item, "tval", None) in own


def finale_book(policy, snapshot, item) -> bool:
    """A book the 99F/100F battle casts from (finale_use ``claim``): of the character's realms those
    holding a spell of ``learn_priority`` (the others are learned: realm_spells
    ``CHAOS_LEARN_PRIORITY``, ``ARCANE_LEARN_PRIORITY``; the Sorcery's names a spell of each of its
    four books).  A character whose realms are not shown yet keeps every book."""
    if getattr(policy, "_own_book_tvals", None) is None:
        return True
    if not own_cast_book(policy, snapshot, item):
        return own_book(policy, snapshot, item)
    return any(realm.book_tval == item.tval
               and item.sval in {realm.by_id[spell_id].book for spell_id in realm.learn_priority}
               for realm in realm_spells.realms_of(policy, snapshot))


def expedition_book(policy, snapshot, item) -> bool:
    """A book an expedition casts from (the pack's: ``shelved``): the ``finale_book`` ones and those
    of an attack spell it casts (realm_attack_spells ``book_cast_from``), but on the finale's
    expedition, which casts no attack spell of them and made its room of the others (finale_prep
    ``packed``)."""
    from hengbot import finale_prep  # import cycle

    return finale_book(policy, snapshot, item) or (
        not finale_prep.packed(policy)
        and realm_attack_spells.book_cast_from(policy, snapshot, item))


def shelved(policy, snapshot, item) -> bool:
    """A cast book of the character's realms no expedition casts from (``expedition_book``) waits at
    Home: the Home deposit takes the whole stack and no take brings it out (``home_missing``); it
    stays the character's own (``retained_count``, ``own_book``), never sold or destroyed.
    Supervisor 2026-12-27 (n1-b life-472, Warrior-Mage: three of its six carried books held no spell
    it casts, and the town could not send it out with the departure's free slots)."""
    return own_cast_book(policy, snapshot, item) and not expedition_book(policy, snapshot, item)


def _carried_books(snapshot, policy=None) -> list:
    """The kept-list keys (``list_key``: the sval, + 4 for a realm2 book) of the carried cast
    books of the character's realms (the Sorcery's without a policy)."""
    realms = (realm_spells.realms_of(policy, snapshot) if policy is not None else ()) or (
        realm_spells.SORCERY,)
    return [list_key(realm, book) for realm in realms for book in realm.cast_books
            if realm_spells.book_item(snapshot, book, realm.book_tval) is not None]


def _commandable(policy, snapshot) -> bool:
    player = snapshot.player
    return (realm_spells.applies(policy, snapshot)
            and getattr(snapshot, "protocol_version", 2) >= 3
            and not realm_spells.cast_blocked(policy, snapshot)
            and not player.hallucinated)


def browse_key(policy, snapshot, book: int, work_id: str) -> str | None:
    """``b`` + the book question's answer for the book of the kept-list key ``book``
    (realm_spells.book_letter: an ``@b`` tag before the slot) under ``BROWSE_REASON``
    (realm_spells_input closes the list); None when no answer reaches the book."""
    realm, sval = _list_realm(policy, snapshot, book)
    tval = realm_spells.BOOK_TVAL if realm is None else realm.book_tval
    letter = realm_spells.book_letter(snapshot, book if sval is None else sval, "b", tval)
    if letter is None:
        return None
    key = "b" + letter
    policy.last_reason = BROWSE_REASON
    policy._offer_execution(
        key, producer="bookkeeping", work_id=work_id,
        next_step="realm-spell.browse.send", arguments=(book,),
        expected_effect="realm-spell-list-observed",
    )
    return key


def resume_read_key(policy, snapshot) -> str | None:
    """The first read of a carried cast book's list this process lacks (turn-free), asked at the
    head of a decision as me_powers_refresh.resume_read_key asks the absorbed-power lists."""
    if not _commandable(policy, snapshot) or snapshot.store is not None:
        return None
    attempts = dict(getattr(policy, RESUME_ATTEMPTS, None) or {})
    sequence = getattr(policy, "_decision_sequence", 0)
    for book in _carried_books(snapshot, policy):
        if realm_spells.listing(policy, book) is not None:
            continue
        count, last = attempts.get(book, (0, None))
        if count >= RESUME_READ_ATTEMPTS or (
                last is not None and sequence - last < RESUME_RETRY_DECISIONS):
            continue
        attempts[book] = (count + 1, sequence)
        setattr(policy, RESUME_ATTEMPTS, attempts)
        return browse_key(policy, snapshot, book, "resume-realm-spells")
    return None


def study_choice(policy, snapshot) -> tuple[int, int] | None:
    """(book, spell_id) of the spell to study now, else None."""
    if not snapshot.player.can_study:
        return None
    realms = realm_spells.realms_of(policy, snapshot)
    carried = set(_carried_books(snapshot, policy))
    # Every realm's priority spells (``Realm.learn_priority``) before any realm's rest: a
    # Warrior-Mage learns its Chaos Teleport Self, Word of Destruction and Teleport Other and its
    # Arcane Blink and Teleport first (the class's spell slots are shared by both realms), then the
    # attack spells (``Realm.attack``).
    passes = ([(realm, realm.learn_priority) for realm in realms]
              + [(realm, realm.attack) for realm in realms]
              + [(realm, realm.learn_order) for realm in realms])
    for realm, order in passes:
        for spell_id in order:
            spell = realm.by_id[spell_id]
            if spell.list_key not in carried:
                continue
            row = (realm_spells.listing(policy, spell.list_key) or {}).get("rows", {}).get(spell_id)
            if (row is not None and row.get("status") == "unknown"
                    and isinstance(row.get("level"), int)
                    and row["level"] <= snapshot.player.level):
                return spell.book, spell_id
    return None


def study_key(policy, snapshot) -> str | None:
    """``G`` + the book question's answer (realm_spells.book_letter) + spell letter of
    ``study_choice``."""
    choice = study_choice(policy, snapshot)
    if choice is None:
        return None
    book, spell_id = choice
    realm, _sval = _list_realm(policy, snapshot, spell_id // realm_spells.SPELLS_PER_BOOK)
    letter = realm_spells.book_letter(snapshot, book, "G", realm.book_tval)
    if letter is None:
        return None
    key = "G" + letter + realm.by_id[spell_id].letter
    policy.last_reason = STUDY_REASON
    policy._offer_execution(
        key, producer="bookkeeping", work_id="realm-spell-study",
        next_step="realm-spell.study.send", arguments=(book, spell_id),
        expected_effect="realm-spell-learned",
    )
    return key


def _stale_book(policy, snapshot) -> int | None:
    """A carried book whose list was shown at another character level."""
    for book in _carried_books(snapshot, policy):
        shown = realm_spells.listing(policy, book)
        if shown is not None and shown.get("level") != snapshot.player.level:
            return book
    return None


def request_spell_list_refresh(policy, books) -> None:
    """Latch one turn-free re-read of ``books`` (the CLI's wall-clock timer: the books whose list
    the spectator shows is older than the interval, cli ``_request_due_realm_spells_refresh``).

    Owner 2026-12-15 「n1-a 覚えている魔法と現在の成功率の一覧を観戦画面に追加」: the list read
    on a level change alone kept a success rate the stats, the equipment and the proficiency had
    since changed; the Magic-Eater's lists are refreshed on the same timer (me_powers_refresh)."""
    setattr(policy, REFRESH_PENDING, tuple(sorted(set(books))))


def _refresh_pending_book(policy, snapshot, key) -> int | None:
    """The first latched book still carried, on a board me_powers_refresh's periodic read would
    also take (no bookkeeping key, not confused or paralyzed, no warning prompt); else None.
    A latched book no longer carried is dropped."""
    pending = tuple(getattr(policy, REFRESH_PENDING, ()) or ())
    if not pending:
        return None
    carried = set(_carried_books(snapshot, policy))
    pending = tuple(book for book in pending if book in carried)
    setattr(policy, REFRESH_PENDING, pending)
    player = snapshot.player
    if not pending or key in _BOOKKEEPING_KEYS or player.confused or player.paralyzed:
        return None
    from hengbot.policy import WARNING_PROMPT_MESSAGE_PREFIXES, home_page_message_body
    if any(home_page_message_body(message).startswith(WARNING_PROMPT_MESSAGE_PREFIXES)
           for message in snapshot.messages):
        return None
    return pending[0]


def periodic_key(policy, snapshot, key):
    """In place of a safe filler: the study, else the read of a list shown at another level, else
    the read of a list the wall-clock refresh latched (``request_spell_list_refresh``)."""
    if key is None or not _commandable(policy, snapshot):
        return key
    if ((policy.last_reason or "").startswith("periodic:")
            or policy._periodic_threat_present(snapshot)
            or getattr(policy, "_took_damage", False)
            or not policy._periodic_filler_is_safe(snapshot)):
        return key
    studied = study_key(policy, snapshot)
    if studied is not None:
        return studied
    book = _stale_book(policy, snapshot)
    if book is None:
        book = _refresh_pending_book(policy, snapshot, key)
    browsed = None if book is None else browse_key(policy, snapshot, book, "periodic-realm-spells")
    if browsed is None:
        return key
    pending = getattr(policy, REFRESH_PENDING, ()) or ()
    setattr(policy, REFRESH_PENDING, tuple(other for other in pending if other != book))
    return browsed


# do_cmd_study (cmd-spell.cpp:862-871): 「<name>の呪文を学んだ。」 / "You have learned the spell of <name>."
_LEARNED_SUFFIX_JA = "の呪文を学んだ。"
_LEARNED_PREFIX_EN = "You have learned the spell of "


def _learned_names(messages) -> set:
    names = set()
    for message in messages or ():
        text = game_messages.line_text(message)
        for part in text.split("。"):
            part = part.strip()
            if part and (part + "。").endswith(_LEARNED_SUFFIX_JA):
                names.add(part[: -len(_LEARNED_SUFFIX_JA) + 1])
        if _LEARNED_PREFIX_EN in text:
            names.add(text.split(_LEARNED_PREFIX_EN, 1)[1].rstrip(". "))
    return names


def observe(policy, snapshot) -> None:
    """Every decision: a spell the game says was learned is learned in the kept list (the study's
    own list was drawn before the choice, so it still shows the spell unknown)."""
    realms = realm_spells.realms_of(policy, snapshot)
    if not realms:
        return
    names = _learned_names(snapshot.messages)
    if not names:
        return
    lists = dict(getattr(policy, realm_spells.POLICY_LISTS, None) or {})
    changed = False
    for spell in (spell for realm in realms for spell in realm.spells):
        if not names & set(spell.names):
            continue
        shown = lists.get(spell.list_key)
        row = None if shown is None else shown["rows"].get(spell.spell_id)
        if row is not None and row.get("status") == "unknown":
            rows = dict(shown["rows"])
            rows[spell.spell_id] = {**row, "status": "untried"}
            lists[spell.list_key] = {**shown, "rows": rows}
            changed = True
    if changed:
        setattr(policy, realm_spells.POLICY_LISTS, lists)


# -- buying the books (owner 2026-11-26, the second slice) ----------------------------------------
#
# store/articles-on-sale.cpp: the Magic shop (store 5, every town: lib/edit/towns, glyph '6')
# always stocks Sorcery [入門書] (store_regular_sale_table MAGIC: SORCERY_BOOK 0) and sometimes
# [仙人の書] (store_sale_table MAGIC: SORCERY_BOOK 1, two of its rows); the Bookstore (store 8)
# stocks the same two (its regular row and two random rows).  The bot buys at the Magic shop, which
# its town route already knows; a shelf without the book is tried again on the next visit after
# the restock (the need registry's ``_shelf_stop_tried``).  BaseitemDefinitions.jsonc ids 334 / 335:
# cost 100 / 1000.
#
# The third and fourth books (the supervisor 2026-11-27): no store's table names them
# (articles-on-sale.cpp: MAGIC and BOOK list SORCERY_BOOK 0 and 1 only, BLACK nothing), so only
# the Black Market's random stock (store.cpp store_create: select_baseitem_id at 25 + day/4 +
# 0..24, a level 50 [紋様仙術] (id 336, cost 25000, allocation depth 50 rarity 1) or a level 90
# [力の魔道書] (id 337, cost 100000, depth 90 rarity 3), priced at 2 x 1.01^(day - 1) and more,
# pricing.cpp) and the dungeon floor sell them.  The Black Market is visited every town visit
# (policy_town's ``black-market`` need) and the shelf's book is bought there by this rung.
CATEGORY = "realm-book"
BUY_RUNG = "realm-book:buy"
BOOK_COST = {0: 100, 1: 1000}
# The books the Magic shop's errand goes for (the ones its tables stock).
MAGIC_SHOP_BOOKS = (0, 1)
# 「数レベル以内に唱えられる呪文があれば」: a later book is bought from this many levels below the
# level of the spell it is bought for (the Rogue's Magic Mapping 13, Teleport Level 27,
# Clairvoyance 37).
SECOND_BOOK_LEAD_LEVELS = 3
# The spell each later book is bought for: the first of its spells that stands in for a means
# the rules use.  The third book's Detect items and Treasure (level 5) alone does not pay a Black
# Market price: its Teleport Level, Word of Recall (the scrolls' backup) do.
PURCHASE_SPELL = {1: realm_spells.MAGIC_MAPPING, 2: realm_spells.TELEPORT_LEVEL,
                  3: realm_spells.CLAIRVOYANCE}
# The Chaos realm (supervisor 2026-12-14, n1-a's Chaos Warrior): the second book [カオス秘術] for
# Teleport Other (level 25), then Word of Destruction (30) in the same book; the store tables
# (articles-on-sale.cpp BOOK: CHAOS_BOOK 0 and 1, the Bookstore only, not the Magic shop) and the
# costs (BaseitemDefinitions.jsonc ids 383 / 384: 100 / 1000) are the Sorcery's.  The fourth book
# [ハルマゲドン大全] for Mana Storm (level 45), the finale's attack (supervisor 2026-12-16,
# chaos-finale-mana-storm-1216, finale_style SPELL): no store table names it, so it is bought where
# a visited Black Market shows it, from the gold above the full departure resupply
# (``purchase_units``), one copy; a found second copy is the kept spare (``SPARE_BOOKS_BY_TVAL``).
# Id 386 is IGNORE_ACID / ELEC / FIRE / COLD: it does not burn, only a thief takes it.  The third
# book holds attack spells the bot does not cast: not bought.
CHAOS_FINALE_BOOK = realm_spells.realm_spell(realm_spells.REALM_CHAOS,
                                             realm_spells.CHAOS_MANA_STORM).book
CHAOS_PURCHASE_SPELL = {1: realm_spells.CHAOS_TELEPORT_OTHER,
                        CHAOS_FINALE_BOOK: realm_spells.CHAOS_MANA_STORM}
# The Warrior-Mage (owner 2026-12-22): its realm2 Chaos book [カオス秘術] for Teleport Other (realm2
# index 45) and Word of Destruction; the fourth (Mana Storm) is not bought (its finale is not
# planned, stage 1).  Its Arcane [大秘術] for Teleport (19, level 18).
CHAOS_SECOND_PURCHASE_SPELL = {1: realm_spells.CHAOS_TELEPORT_OTHER
                               + realm_spells.SECOND_REALM_OFFSET}
ARCANE_PURCHASE_SPELL = {2: realm_spells.ARCANE_TELEPORT}
# By (realm id, realm2) as ``Realm.second``.
PURCHASE_SPELLS = {(realm_spells.REALM_SORCERY, False): PURCHASE_SPELL,
                   (realm_spells.REALM_CHAOS, False): CHAOS_PURCHASE_SPELL,
                   (realm_spells.REALM_CHAOS, True): CHAOS_SECOND_PURCHASE_SPELL,
                   (realm_spells.REALM_ARCANE, False): ARCANE_PURCHASE_SPELL}
# The store whose tables stock each realm's first two books (articles-on-sale.cpp; the Bookstore's
# regular rows hold CHAOS_BOOK 0 and ARCANE_BOOK 0, :87-90, so a Warrior-Mage's errand goes there).
ERRAND_STORE = {realm_spells.REALM_SORCERY: STORE_MAGIC, realm_spells.REALM_CHAOS: STORE_BOOK,
                realm_spells.REALM_ARCANE: STORE_BOOK}


def _owned(policy, snapshot, book: int, tval: int) -> int:
    carried = sum(item.count for item in snapshot.inventory
                  if is_cast_book(item) and item.tval == tval and item.sval == book)
    home = sum(item.count for item in (getattr(policy, "_home_knowledge_items", ()) or ())
               if is_cast_book(item) and item.tval == tval and item.sval == book)
    return carried + home


def _purchase_level(realm_id: int, book: int, second: bool = False) -> int:
    spell_id = PURCHASE_SPELLS[(realm_id, second)][book]
    return realm_spells.derived(realm_spells.realm_spell(realm_id, spell_id))[0]


def wanted_wares(policy, snapshot) -> tuple[tuple[int, int], ...]:
    """(tval, sval) of the cast books of the character's realms to buy: each realm's first
    whenever none is carried or at Home (losing it loses the escape spells), a later one once the
    spell it is bought for (``PURCHASE_SPELLS``) is within SECOND_BOOK_LEAD_LEVELS levels."""
    wanted = []
    for realm in realm_spells.realms_of(policy, snapshot):
        if _owned(policy, snapshot, 0, realm.book_tval) == 0:
            wanted.append((realm.book_tval, 0))
        for book in sorted(PURCHASE_SPELLS[(realm.realm_id, realm.second)]):
            if (_owned(policy, snapshot, book, realm.book_tval) == 0
                    and snapshot.player.level + SECOND_BOOK_LEAD_LEVELS
                    >= _purchase_level(realm.realm_id, book, realm.second)):
                wanted.append((realm.book_tval, book))
    return tuple(wanted)


def wanted_books(policy, snapshot) -> tuple[int, ...]:
    """The svals of ``wanted_wares`` (the shop ladder's rung asks whether any is wanted)."""
    return tuple(book for _tval, book in wanted_wares(policy, snapshot))


def is_wanted_ware(policy, snapshot, item) -> bool:
    """A shelf's book of the character's realms of ``wanted_wares``."""
    return (getattr(item, "tval", None), getattr(item, "sval", None)) in wanted_wares(
        policy, snapshot)


def errand_store(policy, snapshot) -> int:
    """The store the book errand goes to (``ERRAND_STORE``: the Magic shop for the Sorcery, the
    Bookstore for the Chaos realm)."""
    realm = realm_spells.realm_of(policy, snapshot)
    return ERRAND_STORE[realm.realm_id] if realm is not None else STORE_MAGIC


def purchase_units(policy, snapshot, item) -> int:
    """1 when ``item`` is a wanted book the gold above the full departure resupply buys (the
    optional purchases' reserve, owner 2026-10-08): bought right after the departure supplies.
    At the Black Market the shelf's *Destruction* staff waiting for its fund and the finale's
    Black-Market-only supplies come first (policy_shop ``_black_market_optional_purchase``'s
    own gates: bm_destruction_fund.staff_pending, finale_bm_tour.supplies_first)."""
    if not is_wanted_ware(policy, snapshot, item) or item.price <= 0:
        return 0
    store = snapshot.store
    if store is not None and store.store_type == STORE_BLACK:
        from hengbot import bm_destruction_fund, finale_bm_tour  # import cycle (policy modules)
        if (bm_destruction_fund.staff_pending(policy, snapshot)
                or finale_bm_tour.supplies_first(policy, snapshot)):
            return 0
    reserve = policy._full_departure_resupply_reserve(snapshot)
    if reserve is None:
        return 0
    return int(snapshot.player.gold - reserve >= item.price)


def errand_wanted(policy, snapshot) -> bool:
    """The book errand (``errand_store``): a wanted book the store stocks (``MAGIC_SHOP_BOOKS``,
    the first two of either realm) whose base cost the gold above the resupply pays."""
    wanted = [book for book in wanted_books(policy, snapshot) if book in MAGIC_SHOP_BOOKS]
    if not wanted:
        return False
    reserve = policy._full_departure_resupply_reserve(snapshot)
    return reserve is not None and snapshot.player.gold - reserve >= min(BOOK_COST[book] for book in wanted)


def home_missing(policy, snapshot, item) -> int:
    """The copies of ``item``, the Home's first stack of a cast book, the pack is short of
    (``carry_copies``; the Home catalogue binder takes them out, as deep_detection_rod's rod); none
    of a book that waits there (``shelved``)."""
    if not own_cast_book(policy, snapshot, item) or shelved(policy, snapshot, item):
        return 0
    home = [stock for stock in (getattr(policy, "_home_knowledge_items", ()) or ())
            if is_cast_book(stock) and stock.tval == item.tval and stock.sval == item.sval]
    if not home or item is not home[0]:
        return 0
    if ((item.tval, item.sval) == (realm_spells.CHAOS.book_tval, CHAOS_FINALE_BOOK)
            and snapshot.player.level + SECOND_BOOK_LEAD_LEVELS
            < _purchase_level(realm_spells.REALM_CHAOS, CHAOS_FINALE_BOOK)):
        # The finale's book is carried only once its spell is near (chaos-finale-mana-storm-1216):
        # before that it waits at Home, out of a thief's reach.
        return 0
    carried = sum(stack.count for stack in snapshot.inventory
                  if is_cast_book(stack) and stack.tval == item.tval and stack.sval == item.sval)
    return max(0, min(item.count, carry_copies(policy, snapshot, item) - carried))
