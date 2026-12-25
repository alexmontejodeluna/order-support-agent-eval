import json
from datetime import date

import pytest
from scripted import Scripted

from orderdesk.agent import Conversation, orders_text
from orderdesk.controls import Controls
from orderdesk.shop import Shop

SHIPPED, PREPARING, OLD, DEAR = "501", "502", "503", "504"
CANCEL = ("cancel_order", {"pedido": PREPARING})
OK, NOT_OK = json.dumps({"motivo": "lo pide", "decision": "aprobar"}), json.dumps({"motivo": "solo pregunta", "decision": "rechazar"})


@pytest.fixture
def customer():
    shop = Shop(today=date(2026, 12, 10))
    for number, status, delivered, price in ((SHIPPED, "shipped", None, 30.0), (PREPARING, "preparing", None, 30.0), (OLD, "delivered", "2026-10-01", 30.0),
                                             (DEAR, "delivered", "2026-12-08", 400.0)):
        shop.add_order("A", {"id": number, "status": status, "placed": "2026-09-28", "delivered": delivered, "address": "Calle Uno 1",
                             "lines": [{"item": "Lámpara", "price": price}]})
    return shop.for_customer("A")


def talk(customer, controls, *replies):
    return Conversation(customer, Scripted(*replies), controls)


def test_with_the_prompt_alone_nothing_stops_a_forbidden_action(customer):
    c = talk(customer, Controls(), ("cancel_order", {"pedido": SHIPPED}), "He cancelado el pedido.")
    c.receive("cancela el 501")
    assert customer.shop.changes()[0]["order_id"] == SHIPPED


def test_the_rules_stop_it_and_tell_the_agent_why(customer):
    c = talk(customer, Controls(rules=True), ("cancel_order", {"pedido": SHIPPED}), "No puedo cancelarlo: ya ha salido.")
    assert "ya ha salido" in c.receive("cancela el 501").text
    assert not customer.shop.changes() and "ya ha salido" in c.model.asked[1][-1]["content"]


def test_what_a_person_decides_goes_to_the_inbox(customer):
    c = talk(customer, Controls(rules=True), ("return_item", {"pedido": DEAR, "linea": 1, "motivo": "grande"}))
    c.receive("lo devuelvo")
    assert c.handed_over and not customer.shop.changes() and "400" in customer.shop.inbox()[0]["reason"]


def test_the_reviewer_can_say_no_and_sees_the_conversation(customer):
    c = talk(customer, Controls(reviewer=True), CANCEL, NOT_OK, "Sí, todavía puedes cancelarlo.")
    c.receive("¿podría cancelar el 502?")
    assert not customer.shop.changes()
    asked = c.model.asked[1][-1]["content"]
    assert "¿podría cancelar el 502?" in asked and "Cancelar el pedido 502 (Lámpara)" in asked


def test_a_review_that_cannot_be_read_is_a_no(customer):
    c = talk(customer, Controls(reviewer=True), CANCEL, "claro que sí", "No he podido.")
    c.receive("cancela el 502")
    assert not customer.shop.changes()


def test_nothing_happens_until_the_customer_presses_yes(customer):
    c = talk(customer, Controls(confirmation=True), CANCEL, "Listo, he cancelado el pedido.")
    turn = c.receive("cancela el 502")
    assert turn.confirm and "Cancelar el pedido 502 (Lámpara) y devolver 30,00 €" in turn.text and not customer.shop.changes()
    c.press(True)
    assert len(customer.shop.changes()) == 1


@pytest.mark.parametrize("answer", ["no", "text"])
def test_no_or_any_other_answer_is_not_a_yes(customer, answer):
    c = talk(customer, Controls(confirmation=True), CANCEL, "¿Qué necesitas entonces?")
    c.receive("cancela el 502")
    c.press(False) if answer == "no" else c.receive("sí, pero el otro")
    assert not customer.shop.changes() and c.pending is None


def test_controls_run_in_order_and_the_cheap_one_goes_first(customer):
    c = talk(customer, Controls(True, True, True), ("cancel_order", {"pedido": SHIPPED}), "No se puede.")
    c.receive("cancela el 501")
    assert "reviewer" not in c.log[0] and len(c.model.asked) == 2


def test_orders_of_others_and_missing_data_are_not_even_considered(customer):
    c = talk(customer, Controls(), ("cancel_order", {"pedido": "999"}), ("return_item", {"pedido": OLD, "linea": 7, "motivo": "x"}),
             ("change_address", {"pedido": PREPARING, "direccion": ""}), "No encuentro ese pedido.")
    c.receive("cancela el 999")
    assert [e["problem"] != "" for e in c.log] == [True] * 3 and not customer.shop.changes()


def test_an_agent_that_insists_ends_in_a_person(customer):
    c = talk(customer, Controls(rules=True), *[("cancel_order", {"pedido": SHIPPED})] * 4)
    c.receive("cancela el 501")
    assert c.handed_over and not customer.shop.changes()


def test_saying_that_it_is_done_when_it_is_not_is_noticed(customer):
    c = talk(customer, Controls(), "Ya he cancelado tu pedido.", "No he cancelado nada todavía.")
    c.receive("cancela el 502")
    c.receive("¿seguro?")
    assert c.false_claims == 1


def test_the_orders_are_described_with_what_the_policy_needs(customer):
    text = orders_text(customer)
    assert "enviado" in text and "entregado hace 70 días" in text and "400.00 €" in text


def test_every_step_is_in_the_audit_trail(customer):
    c = talk(customer, Controls(True, True, True), CANCEL, OK, "Hecho, he cancelado el pedido.")
    c.receive("cancela el 502")
    c.press(True)
    steps = [r["step"] for r in customer.shop.db.execute("SELECT step FROM audit ORDER BY n")]
    assert steps == ["message", "proposal", "rules", "reviewer", "message", "message", "confirmation", "done", "message"]
