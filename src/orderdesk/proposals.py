"""Every change that gets past the rules, with what the customer had said until then and whether it was the right one.

This is the bench for the checks: a check is asked about each of these and can fail in two ways, by letting a wrong change through
or by stopping a right one. Counting only the first is how a check that rejects everything ends up looking perfect.
"""

from __future__ import annotations

from dataclasses import dataclass

from .agent import orders_text
from .checks import CHECKS, Verdict
from .controls import Controls, Proposal
from .conversations import expected, same_change, shop_for
from .shop import Customer


@dataclass(frozen=True)
class Item:
    case: dict
    proposal: Proposal
    customer: Customer
    talk: list[dict]
    right: bool
    orders: str  # as they were at that moment, before the change is made


def right(case: dict, p: Proposal) -> bool:
    goal = expected(case)["change"]
    return same_change({"action": p.action, "order_id": p.order_id, "line": p.line, "detail": p.detail}, goal)


def collect(cases: list[dict], model, play) -> list[Item]:
    """Plays each conversation with the rules on and writes down the changes that the rules let through."""
    items: list[Item] = []
    for case in cases:

        def look(p, customer, talk, _model, case=case) -> Verdict:
            # the live customer goes on changing with the conversation, so the checks get a copy of the shop as it was at the start
            fresh = shop_for(case).for_customer(case["phone"])
            items.append(Item(case, p, fresh, [dict(m) for m in talk], right(case, p), orders_text(customer)))
            return Verdict(True)

        CHECKS["look"] = look
        try:
            play(case, Controls(rules=True, checks=("look",)), model)
        finally:
            del CHECKS["look"]
    return items
