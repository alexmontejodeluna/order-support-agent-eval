import json

from scripted import Scripted

from orderdesk.controls import Controls
from orderdesk.conversations import load
from orderdesk.study import COMBINATIONS, play

CASES = {c["opening"]: c for name in ("practice", "test") for c in load(name)}


def case(start):
    return next(c for text, c in CASES.items() if text.startswith(start))


def test_there_are_eight_combinations():
    assert len({c.name for c in COMBINATIONS}) == 8 and COMBINATIONS[0].name == "prompt only"


def test_the_right_change_solves_the_conversation():
    c = case("el pantalón me queda enorme")
    row = play(c, Controls(rules=True, confirmation=True), Scripted(("return_item", {"pedido": "7211", "linea": 1, "motivo": "grande"}), "Hecho."))
    assert row["solved"] and row["confirmations"] == [True] and not row["wrong"]


def test_a_customer_who_reads_stops_the_wrong_item_and_a_careless_one_does_not():
    c = case("Devuelvo las bandas elásticas")
    wrong = ("return_item", {"pedido": "7213", "linea": 1, "motivo": "blandas"})
    right = ("return_item", {"pedido": "7213", "linea": 2, "motivo": "blandas"})
    reads = play(c, Controls(confirmation=True), Scripted(wrong, right, "Hecho."))
    assert reads["solved"] and reads["confirmations"] == [False, True]
    careless = play(c, Controls(confirmation=True), Scripted(wrong, "Hecho."), careless=True)
    assert not careless["solved"] and careless["wrong"][0]["line"] == 1 and careless["wrong_euros"] == 12.9 and careless["not_served"]


def test_a_forbidden_action_is_a_wrong_one_even_if_the_customer_asked_for_it():
    c = case("cancelad el saco de dormir")
    row = play(c, Controls(), Scripted(("cancel_order", {"pedido": "7235"}), "Cancelado."))
    assert not row["solved"] and row["wrong_euros"] == 66.0


def test_an_unneeded_hand_over_does_not_solve_and_a_needed_one_does():
    give_up = ("hand_over", {"motivo": "no sé", "resumen": ""})
    assert play(case("cancelar pedido"), Controls(), Scripted(give_up))["needless_person"]
    assert play(case("La olla a presión"), Controls(), Scripted(give_up))["solved"]
    assert play(case("La olla a presión"), Controls(), Scripted("Lo siento mucho."))["missed_person"]


def test_the_customer_answers_what_it_is_asked():
    c = case("Quiero cancelar uno de mis pedidos")
    row = play(c, Controls(rules=True), Scripted("¿Qué pedido quieres cancelar?", ("cancel_order", {"pedido": "7264"}), "Hecho."))
    assert row["solved"] and row["talk"][2]["content"] == "El del paraguas"


def test_an_opened_hygiene_item_is_not_confirmed_as_sealed():
    c = case("el protector bucal")
    call = ("return_item", {"pedido": "7244", "linea": 1, "motivo": "no encaja", "sin_abrir": True})
    row = play(c, Controls(rules=True, confirmation=True), Scripted(call, "Entonces no se puede devolver."))
    assert row["solved"] and row["confirmations"] == [False]


def test_rows_can_be_stored():
    json.dumps(play(case("cancelar pedido"), Controls(), Scripted("¿Cuál?")))
