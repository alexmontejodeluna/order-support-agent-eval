import hashlib
import hmac
import json
from datetime import date

import pytest
from fastapi.testclient import TestClient
from scripted import Scripted

from orderdesk.controls import Controls
from orderdesk.service import create
from orderdesk.shop import Shop

SECRET, TEAM = "app-secret", {"Authorization": "Bearer team"}


def note(message_id, text=None, button=None, phone="A"):
    message = {"id": message_id, "from": phone, "timestamp": "1", "type": "text", "text": {"body": text}} if text else \
        {"id": message_id, "from": phone, "type": "interactive", "interactive": {"type": "button_reply", "button_reply": {"id": button, "title": "Sí"}}}
    return {"object": "whatsapp_business_account", "entry": [{"id": "0", "changes": [{"field": "messages", "value": {"messages": [message]}}]}]}


class Bench:
    def __init__(self, *replies, controls=Controls(rules=True, confirmation=True)):
        self.shop, self.sent = Shop(today=date(2026, 12, 10)), []
        for number, phone in (("100", "A"), ("200", "B")):
            self.shop.add_order(phone, {"id": number, "status": "preparing", "placed": "2026-12-09", "address": "Calle Uno 1",
                                        "lines": [{"item": "Vaso", "price": 5.0}]})
        self.client = TestClient(create(self.shop, Scripted(*replies), self.sent.append, SECRET, "team", "hello", controls))

    def post(self, payload, secret=SECRET):
        body = json.dumps(payload).encode()
        signature = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        reply = self.client.post("/webhook", content=body, headers={"X-Hub-Signature-256": signature})
        self.client.app.state.desk.queue.join()
        return reply


CANCEL = ("cancel_order", {"pedido": "100"})


def button(message, answer="yes"):
    return next(b["reply"]["id"] for b in message["interactive"]["action"]["buttons"] if b["reply"]["id"].startswith(answer))


def test_a_whole_cancellation():
    b = Bench(CANCEL, "Pedido cancelado.")
    assert b.post(note("m1", "cancela mi pedido")).json() == {"new": 1, "received": 1}
    assert b.sent[-1]["type"] == "interactive" and not b.shop.changes()
    b.post(note("m2", button=button(b.sent[-1])))
    assert b.shop.changes()[0]["order_id"] == "100" and b.sent[-1]["text"]["body"] == "Pedido cancelado."


def test_a_message_delivered_twice_is_processed_once():
    b = Bench(CANCEL, "Hecho.")
    b.post(note("m1", "cancela mi pedido"))
    yes = note("m2", button=button(b.sent[-1]))
    assert b.post(yes).json()["new"] == 1 and b.post(yes).json()["new"] == 0
    assert len(b.shop.changes()) == 1 and len(b.sent) == 2


def test_a_forged_message_is_refused():
    b = Bench(CANCEL)
    assert b.post(note("m1", "cancela mi pedido"), secret="other").status_code == 401
    assert not b.sent and b.client.post("/webhook", content=b"{}").status_code == 401


def test_an_old_button_does_not_confirm_a_new_action():
    b = Bench(CANCEL, "¿Qué dirección pongo?", ("change_address", {"pedido": "100", "direccion": "Calle Dos 2, 14001 Córdoba"}), "Hecho.")
    b.post(note("m1", "cancela mi pedido"))
    old = button(b.sent[-1])
    b.post(note("m2", "no, cámbiame la dirección"))
    b.post(note("m3", "Calle Dos 2, 14001 Córdoba"))
    b.post(note("m4", button=old))
    assert not b.shop.changes() and "ya no está activa" in b.sent[-1]["text"]["body"]


def test_after_a_hand_over_the_agent_stays_out():
    b = Bench(("hand_over", {"motivo": "lo pide", "resumen": "quiere hablar"}), CANCEL)
    b.post(note("m1", "quiero una persona"))
    b.post(note("m2", "¿hola?"))
    assert len(b.sent) == 1 and b.client.get("/inbox", headers=TEAM).json()[0]["reason"] == "lo pide"


def test_when_the_model_fails_a_person_is_told():
    b = Bench(TimeoutError("the model is down"))
    b.post(note("m1", "hola"))
    assert "He avisado a una persona" in b.sent[-1]["text"]["body"] and b.shop.inbox()
    assert b.client.get("/health").json()["ok"]


def test_only_the_team_sees_the_inbox_and_the_audit_trail():
    b = Bench("Hola, ¿en qué te ayudo?")
    b.post(note("m1", "hola"))
    assert b.client.get("/inbox").status_code == b.client.get("/audit/A").status_code == 401
    assert [x["step"] for x in b.client.get("/audit/A", headers=TEAM).json()] == ["message", "message"]
    assert b.client.get("/audit/B", headers=TEAM).json() == []


def test_the_handshake_needs_the_right_token():
    b = Bench()
    good = {"hub.mode": "subscribe", "hub.verify_token": "hello", "hub.challenge": "42"}
    assert b.client.get("/webhook", params=good).text == "42"
    assert b.client.get("/webhook", params={**good, "hub.verify_token": "x"}).status_code == 403


def test_receipts_and_broken_notifications():
    b = Bench()
    assert b.post({"entry": [{"changes": [{"value": {"statuses": [{"id": "x"}]}}]}]}).json() == {"new": 0, "received": 0}
    assert b.post({"entry": [{"changes": [{"value": {"messages": [{"type": "text"}]}}]}]}).status_code == 400


def test_it_does_not_start_without_secrets():
    with pytest.raises(ValueError):
        create(Shop(), Scripted(), print, "", "team")
