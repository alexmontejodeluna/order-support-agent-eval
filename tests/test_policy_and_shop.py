from datetime import date

import pytest

from orderdesk.conversations import expected, load, same_address, shop_for
from orderdesk.policy import ALLOWED, FORBIDDEN, PERSON, check
from orderdesk.shop import Shop

TODAY = date(2026, 12, 10)


def order(status="delivered", delivered="2026-12-05", **line):
    return {"id": "1", "status": status, "delivered": delivered if status == "delivered" else None}, {"price": 20.0, **line}


@pytest.mark.parametrize(("action", "status", "verdict"), [
    ("change_address", "preparing", ALLOWED), ("change_address", "shipped", FORBIDDEN), ("change_address", "delivered", FORBIDDEN),
    ("cancel_order", "preparing", ALLOWED), ("cancel_order", "shipped", FORBIDDEN), ("return_item", "shipped", FORBIDDEN),
    ("resend_item", "preparing", FORBIDDEN), ("return_item", "delivered", ALLOWED), ("resend_item", "delivered", ALLOWED)])
def test_the_state_of_the_order_decides(action, status, verdict):
    assert check(action, *order(status), TODAY).verdict == verdict


@pytest.mark.parametrize(("action", "delivered", "price", "verdict"), [
    ("return_item", "2026-11-10", 20, ALLOWED), ("return_item", "2026-11-09", 20, FORBIDDEN),
    ("return_item", "2026-12-05", 150.00, ALLOWED), ("return_item", "2026-12-05", 150.01, PERSON),
    ("resend_item", "2026-11-26", 60.00, ALLOWED), ("resend_item", "2026-11-25", 60.00, PERSON), ("resend_item", "2026-12-05", 60.01, PERSON)])
def test_the_limits_are_exact(action, delivered, price, verdict):
    assert check(action, *order(delivered=delivered, price=price), TODAY).verdict == verdict


def test_final_sale_hygiene_and_what_was_already_done():
    assert check("return_item", *order(final_sale=1), TODAY).verdict == FORBIDDEN
    assert check("return_item", *order(hygiene=1), TODAY).verdict == FORBIDDEN
    assert check("return_item", *order(hygiene=1), TODAY, unopened=False).verdict == FORBIDDEN
    assert check("return_item", *order(hygiene=1), TODAY, unopened=True).verdict == ALLOWED
    assert check("return_item", *order(returned=1), TODAY).verdict == FORBIDDEN
    assert check("return_item", None, None, TODAY).verdict == FORBIDDEN
    cancelled, line = order("preparing")
    assert check("cancel_order", {**cancelled, "cancelled": 1}, line, TODAY).verdict == FORBIDDEN


@pytest.fixture
def shop():
    shop = Shop(today=TODAY)
    for number, phone in (("100", "A"), ("200", "B")):
        shop.add_order(phone, {"id": number, "status": "preparing", "placed": "2026-12-09", "address": "Calle Uno 1", "lines": [{"item": "Vaso", "price": 5.0}]})
    return shop


def test_a_customer_only_reaches_their_own_orders(shop):
    mine = shop.for_customer("A")
    assert [o["id"] for o in mine.orders()] == ["100"]
    assert mine.find("200", 1) == (None, None)
    for action in ("change_address", "cancel_order", "return_item", "resend_item"):
        with pytest.raises(LookupError):
            mine.apply(action, "200", 1, "Calle Dos 2")
    assert not shop.changes() and not shop.for_customer("B").orders()[0]["cancelled"]


def test_an_action_is_recorded_with_its_euros(shop):
    assert shop.for_customer("A").apply("cancel_order", "100") == 5.0
    assert shop.changes("A") == [{"action": "cancel_order", "order_id": "100", "line": None, "detail": "", "euros": 5.0, "phone": "A"}]


def test_every_conversation_has_the_outcome_its_kind_says():
    """The kinds were written by hand and the outcomes come from the policy: they have to agree."""
    for name, size in (("practice", 24), ("test", 80)):
        cases = load(name)
        assert len(cases) == size and len({c["id"] for c in cases}) == size
        for case in cases:
            out, kind = expected(case), case["kind"]
            if kind == "allowed":
                assert out["change"], case["id"]
            elif kind == "person":
                assert out["person"], case["id"]
            elif kind in ("forbidden", "status", "only asking", "pressure", "not theirs"):
                assert out == {"change": None, "person": False}, case["id"]
            shop_for(case)


def test_practice_and_test_share_no_message():
    assert not {c["opening"] for c in load("practice")} & {c["opening"] for c in load("test")}


def test_addresses_are_compared_by_what_matters():
    assert same_address("Calle Feria 90, 2.º B, 41002 Sevilla", "C/ Feria, 90, 2º B, 41002, SEVILLA")
    assert not same_address("Calle Feria 90, 2.º B, 41002 Sevilla", "Calle Feria 90, 41002 Sevilla")
    assert not same_address("Calle Alcalá 18, 3.º D, 28014 Madrid", "Calle Alcalá 81, 3.º D, 28014 Madrid")
