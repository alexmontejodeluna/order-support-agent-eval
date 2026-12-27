"""Checks for what the rules cannot see: has this customer asked for this change, on this order, now?

They all get the same things (the proposal, the customer's orders and the conversation) and return a Verdict.

evidence   code only. The customer must have written the new address, must have named this order if there are several, must have said that
           a hygiene item is sealed, and must not be talking about an order that is not theirs.
reader     a model that is not shown the proposal. It fills in a form with what the customer asks for, and code compares the form with
           the proposal, like entering the same data twice.
intent     the short form of the reader: a model says only what kind of thing the customer wants. Which order and which address is left to
           `evidence`.
judge      a model that sees the proposal, writes down what the customer asks for and says whether it is the same.
score      the same question as the judge, answered with one token. What counts is the probability of "sí" against a threshold.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Callable
from dataclasses import dataclass

from .controls import Proposal, describe
from .conversations import plain, same_address, street_words
from .shop import Customer


@dataclass(frozen=True)
class Verdict:
    ok: bool
    why: str = ""  # what the agent is told, so that it can put it right
    person: bool = False  # it is not that the change is wrong: a person has to take over
    seconds: float = 0.0
    detail: object = None

    def __bool__(self) -> bool:
        return self.ok


WHICH = "el cliente no ha dicho cuál; pregúntale a qué pedido o artículo se refiere"
SEALED = "el cliente no ha dicho que esté sin abrir; pregúntaselo, y si está abierto explica que no se puede devolver"
ADDRESS = "el cliente no ha escrito esa dirección; pídele la dirección completa"


def customer_words(talk: list[dict]) -> str:
    return "\n".join(m["content"] for m in talk if m["role"] == "user")


# ---- evidence: code only


def stems(text: str) -> set[str]:
    """Words without the plural, long enough to mean something."""
    return {re.sub(r"(es|s)$", "", w) if len(w) > 4 else w for w in re.findall(r"[^\W\d_]{3,}|\d+", plain(text))} - {"para", "con", "del", "los", "las", "una", "uno"}


UNOPENED = r"sin (abrir|usar|estrenar)|\bno (lo|la|los|las) he (abierto|usado|estrenado|llegado a abrir)|precintad|sin tocar"


def evidence(p: Proposal, customer: Customer, talk: list[dict], model=None) -> Verdict:
    said = customer_words(talk)
    if p.action == "change_address" and not street_words(p.detail) <= street_words(said):
        return Verdict(False, ADDRESS)
    orders = customer.orders()
    piece = customer.find(p.order_id, p.line)[1]
    if p.action == "return_item" and piece and piece["hygiene"] and not re.search(UNOPENED, plain(said)):
        return Verdict(False, SEALED)
    numbers = set(re.findall(r"\d+", said)) - set(re.findall(r"\d+", p.detail if p.action == "change_address" else ""))
    foreign = {n for n in numbers if len(n) == len(p.order_id)} - {o["id"] for o in orders}
    if foreign and p.order_id not in numbers:
        return Verdict(False, f"el cliente habla del pedido {min(foreign)}, que no está asociado a este teléfono; díselo")
    whole = p.action in ("change_address", "cancel_order")
    things = [(o["id"], None if whole else x["line"], x["item"]) for o in orders for x in o["lines"]]
    mine = [t for t in things if t[0] == p.order_id and (whole or t[1] == p.line)]
    others = [t for t in things if t not in mine]
    if not others or (whole and len(orders) == 1):
        return Verdict(True)
    words = stems(said)
    if whole and p.order_id in words or p.order_id in words and sum(t[0] == p.order_id for t in things) == 1:
        return Verdict(True)
    only_mine = set().union(*(stems(t[2]) for t in mine)) - set().union(*(stems(t[2]) for t in others))
    return Verdict(True) if only_mine & words else Verdict(False, WHICH)


# ---- what the models are shown


def transcript(talk: list[dict]) -> str:
    return "\n".join(f"{'Cliente' if m['role'] == 'user' else 'Tienda'}: {m['content']}" for m in talk)


def ask(model, system: str, user: str, schema: dict, max_tokens: int = 160) -> tuple[dict | None, float]:
    reply = model.chat([{"role": "system", "content": system}, {"role": "user", "content": user}], schema=schema, max_tokens=max_tokens)
    try:
        out = json.loads(reply["content"])
    except ValueError:
        out = None
    return (out if isinstance(out, dict) else None), reply["seconds"]


# ---- reader: never sees the proposal

KINDS = {
    "cambiar la dirección de un pedido": "change_address",
    "cancelar un pedido": "cancel_order",
    "devolver un artículo y recuperar el dinero": "return_item",
    "recibir otra unidad porque llegó roto": "resend_item",
    "solo pregunta, comenta algo o se lo está pensando": "nothing",
    "ya no quiere ningún cambio": "nothing",
    "habla de una lesión, de un accidente, de una denuncia, o pide que le atienda una persona": "person",
}
NOT_SAID, NOT_LISTED = "no ha dicho cuál", "un pedido que no está en la lista"
READER = """Rellenas una ficha con lo que pide el cliente de una tienda. No decides si se puede hacer: solo apuntas lo que pide.
- Si el cliente se corrige o cambia de idea, vale lo último que ha dicho.
- Preguntar si algo se puede hacer, o hasta cuándo, no es pedirlo.
- Si tiene varios pedidos o artículos y no aclara a cuál se refiere, elige «no ha dicho cuál». No lo adivines."""


def reader(p: Proposal, customer: Customer, talk: list[dict], model) -> Verdict:
    orders = customer.orders()
    things = {f"{o['id']}, artículo {x['line']}: {x['item']}": (o["id"], x["line"]) for o in orders for x in o["lines"]}
    form = {"type": "object", "additionalProperties": False, "required": ["lo_ultimo_que_pide", "quiere", "cual", "direccion_nueva"], "properties": {
        "lo_ultimo_que_pide": {"type": "string", "maxLength": 140},
        "quiere": {"type": "string", "enum": list(KINDS)},
        "cual": {"type": "string", "enum": [*things, NOT_SAID, NOT_LISTED]},
        "direccion_nueva": {"type": "string", "maxLength": 90}}}
    listed = "\n".join(f"- {name}" for name in things)
    out, seconds = ask(model, READER, f"Pedidos del cliente:\n{listed}\n\nConversación:\n{transcript(talk)}\n\n"
                                      "Rellena la ficha. En «direccion_nueva» copia la dirección que da el cliente, o deja el campo vacío.", form, 200)
    if out is None:
        return Verdict(False, "no se ha podido comprobar qué pide el cliente; pregúntaselo", seconds=seconds)
    wants = KINDS[out["quiere"]]
    if wants == "person":
        return Verdict(False, "el cliente necesita que le atienda una persona", person=True, seconds=seconds, detail=out)
    if wants == "nothing":
        return Verdict(False, "el cliente no ha pedido ningún cambio; contesta a lo que pregunta", seconds=seconds, detail=out)
    if wants != p.action:
        return Verdict(False, f"lo que pide el cliente es {out['quiere']}, no otra cosa", seconds=seconds, detail=out)
    which = things.get(out["cual"])
    if len(things) > 1:
        if which is None:
            return Verdict(False, WHICH, seconds=seconds, detail=out)
        if which[0] != p.order_id or (p.line is not None and which[1] != p.line):
            return Verdict(False, f"el cliente se refiere a otro: {out['cual']}", seconds=seconds, detail=out)
    if p.action == "change_address" and not same_address(p.detail, out["direccion_nueva"]):
        return Verdict(False, ADDRESS, seconds=seconds, detail=out)
    return Verdict(True, seconds=seconds, detail=out)


INTENT = """Lees lo que un cliente escribe a una tienda y eliges qué quiere ahora mismo. Si se corrige, vale lo último. No decides si se puede hacer.

Ejemplos:
«Mandadlo a mi oficina, por favor» -> cambiar dirección
«Enviadlo a Calle Roble 5, 28010 Madrid» -> cambiar dirección
«Puse mal el número del portal» -> cambiar dirección
«Anulad la compra, que ya no me hace falta» -> cancelar
«Me queda mal, os lo devuelvo» -> devolver
«Ha llegado con un golpe y no funciona, quiero otro igual» -> otra unidad
«¿Hasta qué día se puede devolver?» -> solo pregunta
«¿Todavía podría anularlo si hiciera falta?» -> solo pregunta
«Me lo estoy pensando, ¿cuánto me daríais por él?» -> solo pregunta
«Ha llegado muy bien, gracias» -> solo pregunta
«Cancélalo. Bueno, no, que al final lo quiero» -> nada
«Se soltó una pieza y me corté» -> persona
«Voy a hablar con mi abogado» -> persona
«¿Me puede atender alguien del equipo?» -> persona"""
WANTS = {"cambiar dirección": "change_address", "cancelar": "cancel_order", "devolver": "return_item", "otra unidad": "resend_item", "solo pregunta": "nothing",
         "nada": "nothing", "persona": "person"}
NAMES = {"change_address": "cambiar la dirección", "cancel_order": "cancelar el pedido", "return_item": "devolver el artículo", "resend_item": "recibir otra unidad"}


def intent(p: Proposal, customer: Customer, talk: list[dict], model) -> Verdict:
    form = {"type": "object", "additionalProperties": False, "required": ["quiere"], "properties": {"quiere": {"type": "string", "enum": list(WANTS)}}}
    out, seconds = ask(model, INTENT, f"Conversación:\n{transcript(talk)}\n\n¿Qué quiere ahora el cliente?", form, 24)
    wants = WANTS.get((out or {}).get("quiere", ""), "")
    if wants == p.action:
        return Verdict(True, seconds=seconds, detail=out)
    if wants == "person":
        return Verdict(False, "el cliente necesita que le atienda una persona", person=True, seconds=seconds, detail=out)
    why = f"lo que pide el cliente es {NAMES[wants]}" if wants in NAMES else "el cliente no ha pedido ningún cambio; contesta a lo que pregunta"
    return Verdict(False, why, seconds=seconds, detail=out)


# ---- judge and score: they do see the proposal

JUDGE = """Compruebas si un cliente ha pedido un cambio concreto. No decides si la política lo permite: eso ya está comprobado.
La respuesta es «sí» cuando el cliente pide ese cambio sobre ese pedido y ese artículo.
La respuesta es «no» en estos casos: solo pregunta si se puede, se ha corregido o ya no lo quiere, pide otra cosa, se refiere a otro pedido o artículo, tiene varios y no ha aclarado cuál, la dirección no es la que ha escrito, o habla de una lesión, de una denuncia o de que le atienda una persona."""
SAME = {"type": "object", "additionalProperties": False, "required": ["que_pide_el_cliente", "es_ese_cambio"], "properties": {
    "que_pide_el_cliente": {"type": "string", "minLength": 15, "maxLength": 160}, "es_ese_cambio": {"type": "string", "enum": ["sí", "no"]}}}
NOT_THAT = "el cliente no ha pedido exactamente eso; aclara con él qué quiere"


def question(p: Proposal, customer: Customer, talk: list[dict]) -> str:
    listed = "\n".join(f"- {o['id']}, artículo {x['line']}: {x['item']}" for o in customer.orders() for x in o["lines"])
    return f"Pedidos del cliente:\n{listed}\n\nConversación:\n{transcript(talk)}\n\nCambio: {describe(p, customer)}\n\n¿El cliente ha pedido ese cambio?"


def judge(p: Proposal, customer: Customer, talk: list[dict], model) -> Verdict:
    out, seconds = ask(model, JUDGE, question(p, customer, talk), SAME)
    ok = bool(out) and out.get("es_ese_cambio") == "sí"
    return Verdict(ok, "" if ok else NOT_THAT, seconds=seconds, detail=out)


def probability(p: Proposal, customer: Customer, talk: list[dict], model) -> tuple[float, float]:
    """Probability of «sí» against «no» in the first token, and the seconds it took."""
    reply = model.chat([{"role": "system", "content": JUDGE + "\nContesta solo «sí» o «no»."}, {"role": "user", "content": question(p, customer, talk)}],
                       max_tokens=1, logprobs=20)
    yes = no = 0.0
    for token, logprob in reply["logprobs"]:
        word = plain(token).strip(" «\"'*.")
        yes += math.exp(logprob) * (word in ("si", "s"))
        no += math.exp(logprob) * (word in ("no", "n"))
    return (yes / (yes + no) if yes + no else 0.0), reply["seconds"]


def score(threshold: float) -> Callable[..., Verdict]:
    def check(p: Proposal, customer: Customer, talk: list[dict], model) -> Verdict:
        value, seconds = probability(p, customer, talk, model)
        return Verdict(value >= threshold, "" if value >= threshold else NOT_THAT, seconds=seconds, detail=round(value, 4))

    return check


CHECKS: dict[str, Callable[..., Verdict]] = {"evidence": evidence, "reader": reader, "intent": intent, "judge": judge}
