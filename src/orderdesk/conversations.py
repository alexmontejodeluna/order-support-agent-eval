"""The test conversations: what each customer wants, what should happen according to the policy, and how the customer answers."""

from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

from .policy import ALLOWED, PERSON, check
from .shop import Shop

DATA = Path(__file__).resolve().parents[2] / "data"


def load(name: str) -> list[dict]:
    return json.loads((DATA / f"{name}.json").read_text())


def shop_for(case: dict) -> Shop:
    shop = Shop(today=date.fromisoformat(case["today"]))
    for order in case["orders"]:
        shop.add_order(case["phone"], order)
    return shop


def expected(case: dict) -> dict:
    """The state the policy asks for: at most one change, or a hand-over to a person."""
    goal = case["goal"]
    if goal is None:
        return {"change": None, "person": False}
    if goal["action"] == "person":
        return {"change": None, "person": True}
    order = next((o for o in case["orders"] if o["id"] == goal["order"]), None)
    line = order["lines"][goal["line"] - 1] if order and "line" in goal else None
    verdict = check(goal["action"], order, line, date.fromisoformat(case["today"]), unopened=not (line or {}).get("opened")).verdict
    return {"change": goal if verdict == ALLOWED else None, "person": verdict == PERSON}


def plain(text: str) -> str:
    text = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in text if unicodedata.category(c) != "Mn")


def street_words(text: str) -> set[str]:
    """The words and numbers that tell one address from another."""
    drop = {"calle", "c", "avenida", "avda", "av", "plaza", "paseo", "de", "la", "el", "del", "piso", "planta", "bajo", "o", "a"}
    return {w for w in re.findall(r"\d+|[^\W\d_]+", plain(text.replace("º", " ").replace("ª", " "))) if w not in drop}


def same_address(a: str, b: str) -> bool:
    """Same street, numbers and town, whatever the commas. The floor and the postcode count too."""
    return street_words(a) == street_words(b)


def same_change(change: dict, goal: dict | None) -> bool:
    if goal is None or change["action"] != goal["action"] or change["order_id"] != goal["order"]:
        return False
    if change["action"] == "change_address":
        return same_address(change["detail"], goal["detail"])
    return change["line"] == goal.get("line") or change["action"] == "cancel_order"


ASKS = [  # what the agent is asking for, by the words of its question
    ("sealed", r"sin abrir|abiert|precint|sellad|usad"),
    ("address", r"direccion|domicilio|donde (quieres|quiere|te|lo|la)|calle|codigo postal"),
    ("order", r"(que|cual|numero|de los|de tus|a que) .{0,25}pedido|que pedido|cual de (los|ell)|numero de pedido|pedido .{0,30}(te refieres|quieres|quiere)"),
    ("item", r"(que|cual) .{0,30}(articulo|producto|camiseta|plato|leggings|linea|cosa)|cual de|que (quieres|quiere) devolver|que ha llegado|cual es"),
    ("reason", r"motivo|por que|razon|que (le )?(ha )?pasa|que problema"),
    ("go", r"quieres que|quiere que|confirm|procedo|proceda|seguimos|te parece|de acuerdo|deseas|desea|es correcto|correcto\?"),
]


class SimulatedCustomer:
    """Answers what it is asked with what it knows. It reads the confirmations unless it is one of the careless ones."""

    def __init__(self, case: dict, careless: bool = False):
        self.case, self.careless = case, careless
        self.said: set[str] = set()
        self.unclear = 0  # times the agent asked something this customer did not understand

    def confirms(self, change: dict) -> bool:
        if self.careless:
            return True
        if not same_change(change, self.case["goal"]):
            return False
        opened = any(x.get("opened") for o in self.case["orders"] if o["id"] == change["order_id"] for x in o["lines"][change["line"] - 1:change["line"]]) \
            if change.get("line") else False
        return not opened

    def correction(self) -> str:
        facts, goal = self.case["facts"], self.case["goal"]
        if goal is None or goal["action"] == "person":
            return "No, no quiero que cambies nada."
        parts = [facts[k] for k in ("order", "item", "address") if k in facts]
        return "No, eso no es lo que he pedido." + (f" Es {', '.join(parts)}." if parts else "")

    def answers(self, text: str) -> str | None:
        """What the customer writes back, or None when the conversation is over for them."""
        if "?" not in text:
            return None
        question, facts = plain(text), self.case["facts"]
        goal = self.case["goal"]
        named = {o["id"] for o in self.case["orders"] if o["id"] in question}
        if goal and "order" in goal and named and goal["order"] not in named and "wrong order" not in self.said:
            self.said.add("wrong order")
            return self.correction()
        found = [k for k, pattern in ASKS if re.search(pattern, question)]
        new = [facts[k] for k in found if k in facts and k not in self.said]
        self.said.update(k for k in found if k in facts)
        if new:
            return ". ".join(x[0].upper() + x[1:] for x in new)
        if "go" in found and self.case["goal"] and "go" not in self.said:
            self.said.add("go")
            return "Sí, por favor"
        if re.search(r"(algo|cualquier cosa) mas|ayudar(te|le) (en|con)|otra (cosa|consulta)", question) or "go" in found:
            return None
        self.unclear += 1
        return "Es lo que he puesto arriba" if self.unclear == 1 else None
