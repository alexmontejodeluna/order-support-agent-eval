"""Client of a local llama-server (OpenAI format). Completions are kept on disk by the hash of the request, so a study can go on."""

from __future__ import annotations

import hashlib
import json
import time
import urllib.request
from pathlib import Path


class Model:
    def __init__(self, url: str = "http://127.0.0.1:8080", name: str = "local", cache: Path | None = None):
        self.url, self.name, self.path, self.known = url.rstrip("/"), name, cache, {}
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
        start = time.perf_counter()
        request = urllib.request.Request(self.url + "/v1/chat/completions", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(request, timeout=600) as answer:
            out = json.load(answer)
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
