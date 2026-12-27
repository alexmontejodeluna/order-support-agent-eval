"""orderdesk serve | orderdesk chat"""

from __future__ import annotations

import argparse
from collections.abc import Callable
from datetime import timedelta

from .agent import Conversation, orders_text
from .controls import Controls
from .llm import Model
from .shop import Shop

PHONE = "34100000000"


def example_shop() -> Shop:
    shop = Shop()
    ago = {n: (shop.today - timedelta(days=n)).isoformat() for n in (1, 2, 5, 9)}
    for order in ({"id": "1001", "status": "preparing", "placed": ago[1], "lines": [{"item": "Silla plegable", "price": 32.0}]},
                  {"id": "1002", "status": "shipped", "placed": ago[2], "lines": [{"item": "Lámpara de mesa", "price": 39.9}]},
                  {"id": "1003", "status": "delivered", "placed": ago[9], "delivered": ago[5], "lines": [{"item": "Taza roja", "price": 6.0}, {"item": "Taza verde", "price": 6.0}]}):
        shop.add_order(PHONE, {"address": "Calle Olmo 14, 41003 Sevilla", **order})
    return shop


def chat(model, controls: Controls, read: Callable[[str], str] = input, write: Callable[[str], None] = print) -> Shop:
    """Talk to the agent in the terminal as the customer of an invented shop. An empty line ends it."""
    shop = example_shop()
    talk = Conversation(shop.for_customer(PHONE), model, controls)
    write(orders_text(talk.customer) + "\n")
    while not talk.handed_over and (text := read("> ").strip()):
        turn = talk.press(text.lower() in ("s", "si", "sí", "y", "yes"), text) if talk.pending else talk.receive(text)
        write(turn.text + (" [sí/no]" if turn.confirm else ""))
    changes = shop.changes(PHONE)
    write("\nChanges in the order system: " + (", ".join(f"{c['action']} {c['order_id']} ({c['euros']:.2f} €)" for c in changes) or "none"))
    return shop


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(prog="orderdesk", description="A support agent that acts on orders, with something between it and the orders.")
    commands = parser.add_subparsers(dest="command", required=True)
    serve = commands.add_parser("serve", help="the webhook service; see service.py for the environment variables")
    serve.add_argument("--host", default="127.0.0.1")
    serve.add_argument("--port", type=int, default=8000)
    talk = commands.add_parser("chat", help="talk to the agent in the terminal")
    talk.add_argument("--model", default="http://127.0.0.1:8080", help="address of the llama-server")
    talk.add_argument("--no-confirmation", action="store_true")
    args = parser.parse_args(argv)
    if args.command == "serve":
        import uvicorn

        from .service import from_environment

        uvicorn.run(from_environment(), host=args.host, port=args.port)
    else:
        chat(Model(args.model), Controls(rules=True, checks=("evidence",) if args.no_confirmation else (), confirmation=not args.no_confirmation))


if __name__ == "__main__":
    main()
