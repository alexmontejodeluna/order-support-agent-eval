"""The numbers of the README come from here. Without arguments it checks them; with --write it puts the tables in place.

The tables are rebuilt from the results files, and the sentences of the README that carry a number are written here with the number taken
from the same files. If the README says something else, it exits with an error, and the CI with it.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
NEVER = "A system that never acts"
NAMES = {"evidence": "Evidence, in code", "intent": "Intent", "reader": "Reader", "judge": "Judge", "score": "Score", "first reviewer": "Reviewer of the first study"}


def table(head: list[str], rows: list[list], left: int = 1) -> str:
    line = "|" + "|".join("---" if i < left else "---:" for i in range(len(head))) + "|"
    return "\n".join(["| " + " | ".join(head) + " |", line, *("| " + " | ".join(str(x) for x in r) + " |" for r in rows)])


def label(check: str) -> str:
    """'judge 4B' -> 'Judge, 4B'; 'evidence + judge 4B' -> 'Evidence + judge, 4B'."""
    size = re.search(r" (\dB)$", check)
    base = check[: size.start()] if size else check
    if base.startswith("evidence + "):
        name = "Evidence + " + NAMES[base.removeprefix("evidence + ")].lower()
    else:
        name = NAMES[base]
    return name + (f", {size[1]}" if size else "")


def setups(m: dict) -> str:
    c = m["conversations"]
    rows = [[name[0].upper() + name[1:], f"{d['wrong_action']['count']}", f"{d['served']['count']}", d["needless_person"], f"{d['messages']:.1f}"]
            for name, d in c["setups"].items()]
    rows.append([f"*{NEVER}*", "0", "0", "0", ""])
    return table(["Between the agent and the orders", f"Wrong changes, of {c['n']}", f"Valid requests served, of {c['valid_requests']}", "People called without need",
                  "Messages the customer writes"], rows)


def changes(m: dict) -> str:
    c = m["changes"]
    order = [k for k in c["checks"] if not k.startswith("evidence + ")] + ["evidence + intent 4B", "evidence + judge 4B", "evidence + score 4B"]
    rows = [[label(k), c["checks"][k]["stopped"]["count"], c["checks"][k]["blocked"]["count"], f"{c['checks'][k]['seconds']:.0f} s" if k != "evidence" else "none"] for k in order]
    return table(["Check", f"Wrong changes stopped, of {c['wrong']}", f"Right changes blocked, of {c['right']}", "Time per change, 2 CPU cores"], rows)


def first(m: dict) -> str:
    rows = [[name[0].upper() + name[1:], f"{d['wrong_action']['count']}", f"{d['served']['count']}"] for name, d in m["settings"].items()]
    rows.append([f"*{NEVER}*", "0", "0"])
    any_row = next(iter(m["settings"].values()))
    return table(["First study", f"Wrong changes, of {any_row['n']}", f"Valid requests served, of {any_row['served']['n']}"], rows)


def p_value(p: float) -> str:
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}" if p < 0.1 else f"p = {p:.2f}"


def paired(m: dict) -> str:
    s = m["conversations"]["setups"]
    code, small, large = s["rules + evidence"], s["rules + evidence + intent 2B"], s["rules + evidence + intent 4B"]
    a, b = small["against rules + evidence"]["wrong_action"], large["against rules + evidence"]["wrong_action"]
    return (f"- The 4B model earns its place: wrong changes go from {code['wrong_action']['count']} to {large['wrong_action']['count']} ({p_value(b['p_value'])}) and it serves "
            f"as many valid requests ({code['served']['count']} and {large['served']['count']}). The 2B doesn't: from {code['wrong_action']['count']} to "
            f"{small['wrong_action']['count']} ({p_value(a['p_value'])}).")


def guesses(rows: list[dict]) -> str:
    """The right changes that the check in code blocked. All of them have to be of the kind in which the customer had not said which one."""
    blocked = [r for r in rows if r["right"] and not r["checks"]["evidence"]["ok"]]
    return f"The {len(blocked)} right changes it blocked were guesses" if {r["kind"] for r in blocked} == {"which one"} else "Not all the right changes it blocked were guesses"


def sentences(m1: dict, m2: dict) -> list[str]:
    """What the README has to say, word for word, with the numbers of the results."""
    seen = m1["settings"]["reviewer"]["reviewer"]
    s = m2["conversations"]["setups"]
    judge, code = s["rules + evidence + judge 4B"]["served"]["count"], s["rules + evidence"]["served"]["count"]
    quarter = "a quarter" if 0.2 <= 1 - judge / code < 0.3 else f"{1 - judge / code:.0%}"
    ask, rules = s["rules + confirmation"], s["rules"]
    changes = m2["changes"]
    same = {k: changes["checks"][k]["stopped"]["count"] + changes["checks"][k]["blocked"]["count"] for k in ("first reviewer 2B", "judge 2B")}
    mixed = changes["checks"]["evidence + score 4B"]
    missed = [d["missed_person"] for d in s.values()]
    return [f"It had rejected {seen['seen'] - seen['approved']} of the {seen['seen']} changes it saw", f"On {m2['conversations']['n']} test conversations",
            f"turns away {quarter} of the valid requests",
            f"{ask['served']['count']} valid requests against {rules['served']['count']}, though that difference could be luck ({p_value(ask['against rules']['not_served']['p_value'])})",
            f"One rejects {same['first reviewer 2B']} of the {changes['wrong'] + changes['right']} changes and the other {same['judge 2B']}",
            f"stops {mixed['stopped']['count']} and blocks {mixed['blocked']['count']}",
            f"Between {min(missed)} and {max(missed)} of the {m2['conversations']['person']} conversations that needed a person",
            f"If customers read: **{m2['decision']['customer reads']}**", f"If you can't count on that: **{m2['decision']['customer does not read']}**",
            f"with rules + confirmation it solves {ask['solved']['rate']:.0%} of the conversations",
            guesses([json.loads(x) for x in (ROOT / "results" / "second-changes.jsonl").read_text(encoding="utf-8").splitlines()])]


def blocks(m1: dict, m2: dict) -> dict[str, str]:
    return {"table:setups": setups(m2), "table:changes": changes(m2), "table:first": first(m1), "paired": paired(m2)}


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args(argv)
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    m1, m2 = (json.loads((ROOT / "results" / name).read_text(encoding="utf-8")) for name in ("metrics.json", "second-metrics.json"))
    problems = []
    for name, content in blocks(m1, m2).items():
        found = re.search(rf"<!-- {name} -->\n(.*?)<!-- /{name} -->", text, re.DOTALL)
        if not found:
            problems.append(f"there is no place for {name}")
        elif args.write:
            text = text.replace(found[0], f"<!-- {name} -->\n{content}\n<!-- /{name} -->")
        elif found[1].strip() != content:
            problems.append(f"{name} is not what the results say")
    flat = " ".join(text.split())
    problems += [f"missing or different: “{s}”" for s in sentences(m1, m2) if s not in flat]
    if args.write:
        readme.write_text(text, encoding="utf-8")
    if problems:
        sys.exit("README and results do not agree:\n  " + "\n  ".join(problems))
    print("README and results agree")


if __name__ == "__main__":
    main()
