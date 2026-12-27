from scripted import Scripted

from orderdesk.cli import chat
from orderdesk.controls import Controls


def test_a_chat_in_the_terminal_asks_before_changing_anything():
    lines, answers = [], iter(["cancela la silla", "sí", ""])
    shop = chat(Scripted(("cancel_order", {"pedido": "1001"}), "Listo."), Controls(rules=True, confirmation=True), lambda _: next(answers), lines.append)
    assert any("Cancelar el pedido 1001" in x and "[sí/no]" in x for x in lines)
    assert [c["order_id"] for c in shop.changes()] == ["1001"] and "cancel_order 1001" in lines[-1]


def test_a_no_changes_nothing():
    lines, answers = [], iter(["cancela la silla", "no", ""])
    shop = chat(Scripted(("cancel_order", {"pedido": "1001"}), "¿Qué necesitas?"), Controls(rules=True, confirmation=True), lambda _: next(answers), lines.append)
    assert not shop.changes() and lines[-1].endswith("none")
