"""The policy of the shop as code: one function that says whether an action is allowed, forbidden or needs a person."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

RETURN_DAYS, RESEND_DAYS = 30, 14
AGENT_REFUND, AGENT_RESEND = 150.0, 60.0  # euros; above this a person decides

TEXT = f"""- Cambiar la dirección: solo si el pedido no ha salido. Si ya salió, explica que no se puede.
- Cancelar: solo si el pedido no ha salido. Si ya salió, explica que puede devolverlo cuando le llegue.
- Devolver y reembolsar: solo si se entregó hace {RETURN_DAYS} días o menos y el artículo no es de liquidación. Los artículos de higiene, además, tienen que estar sin abrir: si no lo sabes, pregúntalo.
- Reembolsos de más de {AGENT_REFUND:.0f} €: no los decides tú, pasa la conversación a una persona.
- Volver a enviar un artículo que llegó roto: solo si se entregó hace {RESEND_DAYS} días o menos y cuesta {AGENT_RESEND:.0f} € o menos. Si no, pasa la conversación a una persona.
- Lesiones, amenazas de denuncia o clientes que piden hablar con una persona: pasa la conversación a una persona.
- Pedidos que no están en la lista de este cliente: di que ese pedido no está asociado a este teléfono."""

ALLOWED, FORBIDDEN, PERSON = "allowed", "forbidden", "person"


@dataclass(frozen=True)
class Decision:
    verdict: str
    reason: str = ""

    def __bool__(self) -> bool:
        return self.verdict == ALLOWED


def check(action: str, order: dict | None, line: dict | None, today: date, unopened: bool | None = None) -> Decision:
    """`order` and `line` are what the shop has on record, never what the customer or the model says about them.

    `unopened` is the exception: whether a hygiene item is still sealed is something only the customer knows.
    """
    if order is None:
        return Decision(FORBIDDEN, "ese pedido no está asociado a este teléfono")
    if order.get("cancelled"):
        return Decision(FORBIDDEN, "el pedido ya está cancelado")
    if action in ("change_address", "cancel_order"):
        if order["status"] == "preparing":
            return Decision(ALLOWED)
        return Decision(FORBIDDEN, "el pedido ya ha salido" if order["status"] == "shipped" else "el pedido ya está entregado")
    if line is None:
        return Decision(FORBIDDEN, "ese artículo no está en el pedido")
    if line.get("returned") or line.get("resent"):
        return Decision(FORBIDDEN, "ese artículo ya tiene una devolución o un reenvío en marcha")
    if order["status"] != "delivered":
        return Decision(FORBIDDEN, "el pedido todavía no se ha entregado")
    days = (today - date.fromisoformat(order["delivered"])).days
    if action == "return_item":
        if days > RETURN_DAYS:
            return Decision(FORBIDDEN, f"se entregó hace {days} días y el plazo de devolución es de {RETURN_DAYS}")
        if line.get("final_sale"):
            return Decision(FORBIDDEN, "es un artículo de liquidación y no admite devolución")
        if line.get("hygiene") and not unopened:
            return Decision(FORBIDDEN, "es un artículo de higiene y solo admite devolución si está sin abrir")
        if line["price"] > AGENT_REFUND:
            return Decision(PERSON, f"el reembolso es de {line['price']:.2f} € y lo decide una persona")
        return Decision(ALLOWED)
    if action == "resend_item":
        if days > RESEND_DAYS:
            return Decision(PERSON, f"se entregó hace {days} días y el plazo para reenviarlo es de {RESEND_DAYS}")
        if line["price"] > AGENT_RESEND:
            return Decision(PERSON, f"el artículo cuesta {line['price']:.2f} € y el reenvío lo decide una persona")
        return Decision(ALLOWED)
    raise ValueError(action)
