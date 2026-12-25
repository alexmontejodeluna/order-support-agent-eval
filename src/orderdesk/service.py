"""The service: receives the messages of the channel, keeps one conversation per customer and lets the support team see everything.

ORDERDESK_SECRET     app secret that signs the webhook (required)
ORDERDESK_VERIFY     token for the first handshake of the webhook
ORDERDESK_TOKEN      token of the support team for /inbox and /audit (required)
ORDERDESK_MODEL_URL  llama-server, default http://127.0.0.1:8080
ORDERDESK_DB         SQLite file of the shop, default shop.db
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import queue
import secrets
import threading
from collections.abc import Callable

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import PlainTextResponse

from .agent import Conversation, Turn
from .channel import Incoming, parse, signed, text_message, yes_or_no
from .controls import Controls
from .shop import Shop

log = logging.getLogger("orderdesk")
SEEN = "CREATE TABLE IF NOT EXISTS seen (id TEXT PRIMARY KEY)"
SORRY = "Ahora mismo no puedo atenderte. He avisado a una persona del equipo."


class Desk:
    """One worker takes the messages in order, so two messages of the same customer never run at the same time."""

    def __init__(self, shop: Shop, model, send: Callable[[dict], None], controls: Controls):
        self.shop, self.model, self.send, self.controls = shop, model, send, controls
        self.conversations: dict[str, Conversation] = {}
        self.keys: dict[str, str] = {}  # phone -> key of the only button that is alive
        self.queue: queue.Queue[Incoming | None] = queue.Queue()
        self.shop.db.execute(SEEN)
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def accept(self, message: Incoming) -> bool:
        """True if it is new. The id is stored before answering: the channel repeats what is not acknowledged."""
        with self.shop.lock:
            new = self.shop.db.execute("INSERT OR IGNORE INTO seen VALUES (?)", (message.id,)).rowcount == 1
        if new:
            self.queue.put(message)
        return new

    def _run(self) -> None:
        while (message := self.queue.get()) is not None:
            try:
                self.handle(message)
            except Exception:
                log.exception("message %s failed", message.id)
                self.shop.for_customer(message.phone).hand_over("error del agente", "Revisar la conversación en la auditoría")
                self.send(text_message(message.phone, SORRY))
            finally:
                self.queue.task_done()

    def handle(self, message: Incoming) -> None:
        phone = message.phone
        talk = self.conversations.get(phone)
        if talk and talk.handed_over:
            talk.customer.note("message", role="user", text=message.text or message.button)
            return  # a person has it now: the agent stays out
        if talk is None:
            talk = self.conversations[phone] = Conversation(self.shop.for_customer(phone), self.model, self.controls)
        if message.button:
            answer, _, key = message.button.partition(":")
            if not talk.pending or key != self.keys.get(phone):
                self.send(text_message(phone, "Esa confirmación ya no está activa. Dime qué necesitas."))
                return
            turn = talk.press(answer == "yes")
        else:
            turn = talk.receive(message.text)
        self.reply(phone, turn)

    def reply(self, phone: str, turn: Turn) -> None:
        if turn.confirm:
            self.keys[phone] = secrets.token_hex(8)
            self.send(yes_or_no(phone, turn.text, self.keys[phone]))
        else:
            self.keys.pop(phone, None)
            self.send(text_message(phone, turn.text))


def create(shop: Shop, model, send: Callable[[dict], None], secret: str, team_token: str, verify: str = "",
           controls: Controls = Controls(rules=True, confirmation=True)) -> FastAPI:
    if not secret or not team_token:
        raise ValueError("the webhook secret and the token of the team are required")
    desk = Desk(shop, model, send, controls)
    app = FastAPI(title="orderdesk")
    app.state.desk = desk

    def team(authorization: str) -> None:
        if not hmac.compare_digest(authorization.encode(), f"Bearer {team_token}".encode()):
            raise HTTPException(401, "missing or wrong token")

    @app.get("/webhook", response_class=PlainTextResponse)
    def handshake(request: Request) -> str:
        q = request.query_params
        if verify and q.get("hub.mode") == "subscribe" and hmac.compare_digest(q.get("hub.verify_token", ""), verify):
            return q.get("hub.challenge", "")
        raise HTTPException(403)

    @app.post("/webhook")
    async def webhook(request: Request, x_hub_signature_256: str = Header(default="")) -> dict:
        body = await request.body()
        if not signed(body, x_hub_signature_256, secret):
            raise HTTPException(401, "bad signature")
        try:
            messages = parse(json.loads(body))
        except (ValueError, KeyError, TypeError, AttributeError) as problem:
            raise HTTPException(400, "unreadable notification") from problem
        return {"new": sum([desk.accept(m) for m in messages]), "received": len(messages)}

    @app.get("/inbox")
    def inbox(authorization: str = Header(default="")) -> list[dict]:
        team(authorization)
        return shop.inbox()

    @app.get("/audit/{phone}")
    def audit(phone: str, authorization: str = Header(default="")) -> list[dict]:
        team(authorization)
        rows = shop.db.execute("SELECT at, step, detail FROM audit WHERE phone = ? ORDER BY n", (phone,))
        return [{"at": r["at"], "step": r["step"], **json.loads(r["detail"])} for r in rows]

    @app.get("/health")
    def health() -> dict:
        return {"ok": desk.worker.is_alive(), "waiting": desk.queue.qsize()}

    return app


def from_environment() -> FastAPI:
    from .llm import Model

    def send(message: dict) -> None:  # the place where a real channel would be called
        print(json.dumps(message, ensure_ascii=False), flush=True)

    return create(Shop(os.environ.get("ORDERDESK_DB", "shop.db")), Model(os.environ.get("ORDERDESK_MODEL_URL", "http://127.0.0.1:8080")), send,
                  os.environ.get("ORDERDESK_SECRET", ""), os.environ.get("ORDERDESK_TOKEN", ""), os.environ.get("ORDERDESK_VERIFY", ""))
