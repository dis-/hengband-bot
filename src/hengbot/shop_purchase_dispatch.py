"""Execute the live purchase choice through the shared shop admission path."""

from hengbot.purchase_rungs import PurchaseContext, PurchaseSelection


def next_purchase_key(policy, snapshot):
    previous = getattr(policy, "_shop_selection_commits", False)
    policy._shop_selection_commits = True
    try:
        item = policy._next_purchase(snapshot)
    finally:
        policy._shop_selection_commits = previous
    if item is None:
        return None
    matches = policy._matching_live_purchase_rungs(snapshot, item)
    selection = PurchaseSelection(
        matches[0] if matches else None, item, snapshot.store.store_type,
        PurchaseContext(snapshot), policy._purchase_quantity(snapshot, item),
    )
    return policy._shop_purchase_key(snapshot, selection)


UNBINDABLE_SALE = "shop:sale-inscription-unavailable-leave"


def past_unbindable_sale(policy, snapshot, sale_key):
    """The page's purchase in place of a sale that has no operation, else ``sale_key``.

    A sale is composed by inscribing its own ``@`` tag (policy_shop ``_batch_sell_key``); a ware
    whose inscription already binds a command (``@v0=g`` on a torch) is never overwritten, so its
    sale can be composed in no store and the leave it answers ends the visit with the page's
    purchase unbought.  n1-a life-550 2026-12-15 16:21: the General store's surplus-torch sale (a
    torch inscribed ``@v0``) left the page twice with Rations 0 of 7 on the shelf at 4 gold and
    5287 in the purse; the 1F run's departure refused for food and the visit stopped on
    town:blocked:survival:food_ready."""
    if policy.last_reason != UNBINDABLE_SALE:
        return sale_key
    purchase = next_purchase_key(policy, snapshot)
    if purchase is not None or policy.last_reason == "shop:purchase-deferred":
        return purchase
    policy.last_reason = UNBINDABLE_SALE
    return sale_key
