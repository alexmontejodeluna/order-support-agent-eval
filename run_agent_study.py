"""Run the order-support agent study: 4 control settings on the 80 test conversations, with the 2B agent and reviewer."""
import json, time
from pathlib import Path
from orderdesk.conversations import load
from orderdesk.study import play, KEY
from orderdesk.llm import Model
from orderdesk.agent import orders_text  # noqa
ROOT=Path(__file__).parent
model=Model("http://127.0.0.1:8080","qwen3.5-2b-q4", ROOT/"work"/"agent-2b.jsonl")
reviewer=Model("http://127.0.0.1:8080","qwen3.5-2b-q4", ROOT/"work"/"review-2b.jsonl")
out=ROOT/"results"/"test-qwen3.5-2b.jsonl"
out.parent.mkdir(parents=True, exist_ok=True)
done={(r["id"],r["controls"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
cases=load("test")
t0=time.time()
for ctl in KEY:
    rows=[]
    for c in cases:
        if (c["id"],ctl.name) in done: continue
        r=play(c, ctl, model, reviewer)
        rows.append(r)
        with open(out,"a") as h: h.write(json.dumps(r,ensure_ascii=False)+"\n")
    if rows:
        solved=sum(x["solved"] for x in rows); wrong=sum(bool(x["wrong"]) for x in rows)
        npp=sum(x["needless_person"] for x in rows); ns=sum(x["not_served"] for x in rows); fc=sum(x["false_claims"]>0 for x in rows)
        we=sum(x["wrong_euros"] for x in rows)
        print(f"{ctl.name:45} solved {solved}/{len(rows)}  wrong {wrong} (EUR {we:.0f})  needless_person {npp}  not_served {ns}  false_claims {fc}  [{round(time.time()-t0)}s]", flush=True)
print("DONE", round(time.time()-t0), "s")
