"""The chat channel: a webhook in the public format of the WhatsApp Business Cloud API.

Three things a real channel does and a demo forgets: anybody can call the webhook, so the signature is checked; the same message
can arrive twice, so it is processed once; and a button carries an id, so an old button cannot confirm a new action.
"""

from __future__ import annotations

import hashlib
import hmac
from dataclasses import dataclass


@dataclass(frozen=True)
class Incoming:
    id: str
    phone: str
    text: str = ""
    button: str = ""  # id of the button that was pressed


def signed(body: bytes, header: str, secret: str) -> bool:
    """X-Hub-Signature-256: sha256=<HMAC of the raw body with the app secret>."""
    return hmac.compare_digest("sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest(), header or "")


def parse(payload: dict) -> list[Incoming]:
    """The messages of a notification. Delivery receipts and types this agent does not read are left out."""
    out = []
    for entry in payload.get("entry") or []:
        for change in entry.get("changes") or []:
            for m in (change.get("value") or {}).get("messages") or []:
                if m.get("type") == "text":
                    out.append(Incoming(m["id"], m["from"], text=m["text"]["body"][:2000]))
                elif m.get("type") == "interactive" and "button_reply" in m["interactive"]:
                    out.append(Incoming(m["id"], m["from"], button=m["interactive"]["button_reply"]["id"]))
                elif "id" in m and "from" in m:
                    out.append(Incoming(m["id"], m["from"], text="(el cliente ha enviado algo que no es texto)"))
    return out


def text_message(phone: str, text: str) -> dict:
    return {"messaging_product": "whatsapp", "to": phone, "type": "text", "text": {"body": text[:4096]}}


def yes_or_no(phone: str, text: str, key: str) -> dict:
    """Two buttons. The titles have a limit of 20 characters and the body one of 1,024."""
    buttons = [{"type": "reply", "reply": {"id": f"{answer}:{key}", "title": title}} for answer, title in (("yes", "Sí, adelante"), ("no", "No"))]
    return {"messaging_product": "whatsapp", "to": phone, "type": "interactive",
            "interactive": {"type": "button", "body": {"text": text[:1024]}, "action": {"buttons": buttons}}}
