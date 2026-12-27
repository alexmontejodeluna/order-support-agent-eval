"""Client of a local llama-server (OpenAI format). Completions are kept on disk by the hash of the request, so a study can go on."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path

MARK = "\u2063"


class Model:
    """`slot`: with a server started with --slot-save-path, the state after the instructions is computed once and restored for each new
    conversation, in that slot. It only saves time: the instructions are most of the prompt. `varies` is where they stop being the same."""

    def __init__(self, url: str = "http://127.0.0.1:8080", name: str = "local", cache: Path | None = None, slot: int | None = None, varies: str = ""):
        self.url, self.name, self.path, self.known = url.rstrip("/"), name, cache, {}
        self.slot, self.varies, self.saved, self.last = slot, varies, set(), []
        if cache and cache.exists():
            self.known = {row["key"]: row for row in map(json.loads, cache.read_text().splitlines())}

    def chat(self, messages: list[dict], tools: list[dict] | None = None, schema: dict | None = None, max_tokens: int = 220,
             logprobs: int = 0) -> dict:
        """Returns {"content", "calls": [{"name", "arguments"}], "seconds", "tokens"}."""
        body = {"messages": messages, "temperature": 0, "top_k": 1, "seed": 1, "max_tokens": max_tokens, "cache_prompt": True,
                "chat_template_kwargs": {"enable_thinking": False}}
        if tools:
            body |= {"tools": tools, "tool_choice": "auto", "parallel_tool_calls": False}
        if schema:
            body["response_format"] = {"type": "json_schema", "json_schema": {"name": "answer", "strict": True, "schema": schema}}
        if logprobs:
            body |= {"logprobs": True, "top_logprobs": logprobs}
        key = hashlib.sha256(json.dumps([self.name, body], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        if key in self.known:
            return self.known[key]["reply"]
        if self.slot is not None:
            self._restore(messages, tools)
            body["id_slot"] = self.slot
        start = time.perf_counter()
        out = self._post("/v1/chat/completions", body)
        message = out["choices"][0]["message"]
        calls = []
        for call in message.get("tool_calls") or []:
            try:
                arguments = json.loads(call["function"]["arguments"] or "{}")
            except json.JSONDecodeError:
                arguments = {}
            calls.append({"name": call["function"]["name"], "arguments": arguments if isinstance(arguments, dict) else {}})
        reply = {"content": (message.get("content") or "").strip(), "calls": calls, "seconds": round(time.perf_counter() - start, 3),
                 "tokens": [out["usage"]["prompt_tokens"], out["usage"]["completion_tokens"]]}
        if logprobs:
            first = ((out["choices"][0].get("logprobs") or {}).get("content") or [{}])[0]
            reply["logprobs"] = [[t["token"], t["logprob"]] for t in first.get("top_logprobs", [])]
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with open(self.path, "a") as handle:
                handle.write(json.dumps({"key": key, "reply": reply}, ensure_ascii=False) + "\n")
            self.known[key] = {"reply": reply}
        return reply

    def _post(self, path: str, body: dict) -> dict:
        request = urllib.request.Request(self.url + path, json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as answer:
            return json.load(answer)

    def _restore(self, messages: list[dict], tools: list[dict] | None) -> None:
        """Leave the slot right after the instructions, unless the request goes on with the conversation that is already there."""
        going_on, self.last = messages[: len(self.last)] == self.last and bool(self.last), [dict(m) for m in messages]
        if going_on:
            return
        system = messages[0]["content"]
        head, found, _ = system.partition(self.varies) if self.varies else (system, "", "")
        marked = [{"role": "system", "content": head + found + MARK}, {"role": "user", "content": "-"}] if found else [messages[0], {"role": "user", "content": MARK}]
        name = hashlib.sha256(json.dumps([self.name, head, tools], ensure_ascii=False).encode()).hexdigest()[:20]
        if name not in self.saved:
            body = {"messages": marked, "chat_template_kwargs": {"enable_thinking": False}} | ({"tools": tools} if tools else {})
            prompt = self._post("/apply-template", body)["prompt"].split(MARK)[0]
            self._post("/completion", {"prompt": prompt, "n_predict": 0, "cache_prompt": True, "id_slot": self.slot})
            self._post(f"/slots/{self.slot}?action=save", {"filename": name})
            self.saved.add(name)
        else:
            self._post(f"/slots/{self.slot}?action=restore", {"filename": name})
