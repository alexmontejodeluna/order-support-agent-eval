# Who checks an AI agent that can cancel, refund and resend?

A small AI model answers the support chat of an online shop. It doesn't just talk: it can change a delivery address, cancel an order,
accept a return with its refund, and resend an item that arrived broken. This repository measures what should stand between that agent
and the order system.

**The short answer: put the policy in code, then show the customer exactly what is about to happen and ask.** On 150 test conversations
that beat every reviewing model I tried, as long as the customer reads before pressing Yes. If they don't, a check in code plus a 4B model
remove most of the damage.

**[Try the demo (EN / ES)](https://alexmontejodeluna.github.io/order-support-agent-eval/)**: read twelve real proposals of the agent,
decide which ones to let through, and compare yourself with the checks.

## What reaches the order system

<!-- table:setups -->
| Between the agent and the orders | Wrong changes, of 150 | Valid requests served, of 96 | People called without need | Messages the customer writes |
|---|---:|---:|---:|---:|
| Rules | 46 | 66 | 11 | 1.2 |
| Rules + first reviewer 2B | 0 | 0 | 31 | 1.2 |
| Rules + evidence | 21 | 62 | 35 | 1.2 |
| Rules + evidence + intent 2B | 19 | 61 | 34 | 1.2 |
| Rules + evidence + intent 4B | 10 | 62 | 38 | 1.2 |
| Rules + evidence + judge 4B | 2 | 47 | 52 | 1.2 |
| Rules + confirmation | 0 | 72 | 16 | 2.1 |
| Rules + evidence + confirmation | 0 | 62 | 40 | 1.8 |
| Rules + evidence + intent 2B + confirmation | 0 | 60 | 40 | 1.7 |
| Rules + evidence + intent 4B + confirmation | 0 | 61 | 42 | 1.7 |
| *A system that never acts* | 0 | 0 | 0 |  |
<!-- /table:setups -->

- **Rules** check the shop's policy with what is on record. **Evidence** is also code: the address, the order and "it's still sealed" must be
  in the customer's own words. **Intent** and **judge** are models. In a **confirmation**, code writes what is about to happen and the
  customer presses Yes or No.
- **The rules can't see everything.** They let through changes that the policy allows and nobody asked for. One customer wrote "I need the
  order to go to another address" and the agent made one up.
- **The customer's No is worth more than a reviewer's.** A reviewer can only refuse. The customer says no *and* what they meant, so the agent
  can still get it right. The confirmation served 72 valid requests against 66, though that difference could be luck (p = 0.070).
- **The zero in the confirmation rows is not a finding.** The simulated customer always reads and never slips. A customer who presses Yes
  without reading gets the same result as the row without confirmation. Real people are in between, and the demo has a slider for that.
- **The stricter model is not the better one.** The 4B judge leaves almost no wrong changes and turns away a quarter of the valid requests
  that the check in code was serving.

### Which one I would choose

The rule was [written before measuring](specs/002-who-checks-the-agent/spec.md): fewest wrong changes among the set-ups that serve at least
90% of what the rules alone serve, and a model only stays if it beats the check in code on the same conversations.

- If customers read: **rules + confirmation**. No model, no extra cost, one more message per conversation.
- If you can't count on that: **rules + evidence + intent 4B**, with the confirmation on top.
<!-- paired -->
- The 4B model earns its place: wrong changes go from 21 to 10 (p < 0.001) and it serves as many valid requests (62 and 62). The 2B doesn't: from 21 to 19 (p = 0.50).
<!-- /paired -->

## A check can fail in two ways

Each change that got past the rules was shown to every check, and each check was scored on both mistakes: wrong changes it let through and
right changes it blocked.

![Wrong changes stopped against right changes blocked, for each check](results/checks.png)

<!-- table:changes -->
| Check | Wrong changes stopped, of 46 | Right changes blocked, of 66 | Time per change, 2 CPU cores |
|---|---:|---:|---:|
| Evidence, in code | 25 | 4 | none |
| Reader, 2B | 35 | 39 | 9 s |
| Intent, 2B | 10 | 1 | 2 s |
| Judge, 2B | 5 | 1 | 6 s |
| Reviewer of the first study, 2B | 46 | 66 | 6 s |
| Score, 2B | 32 | 23 | 1 s |
| Reader, 4B | 36 | 37 | 18 s |
| Intent, 4B | 21 | 1 | 5 s |
| Judge, 4B | 42 | 17 | 13 s |
| Reviewer of the first study, 4B | 34 | 37 | 22 s |
| Score, 4B | 36 | 6 | 4 s |
| Evidence + intent, 4B | 36 | 5 | 5 s |
| Evidence + judge, 4B | 44 | 18 | 13 s |
| Evidence + score, 4B | 41 | 8 | 4 s |
<!-- /table:changes -->

The reviewer of the first study and the new judge are the **same 2B model with different instructions**. One rejects 112 of the 112 changes
and the other 6. Neither is telling right from wrong, and you only see it if you count the right changes that were blocked.

The check in code is a little better than its row. The 4 right changes it blocked were guesses: the customer hadn't said which of two things
they meant, and the agent happened to pick the right one.

There is one loose end. Evidence + score with the 4B stops 41 and blocks 8, which looks as good as the set-up I chose. It wasn't among the
ones fixed for the whole conversations, so I don't know what it does there.

## What the first study got wrong

The first version of this page, on 26 December 2026, said that a reviewing model made the agent safe because it took the wrong changes to
zero. It had rejected 90 of the 91 changes it saw. I read the errors and did not look at who was being turned away. The recorded runs are the
same; the conclusion was wrong, and that is why there is a second study.

<!-- table:first -->
| First study | Wrong changes, of 80 | Valid requests served, of 33 |
|---|---:|---:|
| Prompt only | 46 | 23 |
| Rules | 14 | 21 |
| Reviewer | 0 | 1 |
| Rules + reviewer + confirmation | 0 | 1 |
| *A system that never acts* | 0 | 0 |
<!-- /table:first -->

## How it is measured

- **The final state of the orders decides**, not how the chat reads. The [policy](src/orderdesk/policy.py) is one function, and the same
  function gives the expected result of each test.
- **Two sets of conversations.** The 104 of the first study were used to design the checks. The 150 of the second were committed before the
  first check was coded, and the checks and the decision rule before those 150 were run.
- **Two reference lines**: a system that never acts, and the rules alone.
- Intervals are exact (Clopper-Pearson, 95%) and comparisons are paired (McNemar) on the same conversations.
- [`report.py`](src/orderdesk/report.py) rebuilds the tables of this page from the results, and the CI fails if one number differs.

## What this does not show

- **Invented shop, invented customers.** I wrote the orders and the conversations, so the second set was new to the checks but not to me. It
  also insists on confusing cases: the share of errors is not what a real shop would see.
- **The agent is weak on purpose.** A 2B model makes many mistakes and often can't recover from a No. With a stronger agent, the checks would
  have less to stop and would lose fewer customers.
- **Nothing larger than 4B was tried as a reviewer**, and nobody tried to break the checks on purpose.
- **Injuries and legal threats still slip through.** Between 3 and 7 of the 10 conversations that needed a person didn't reach one, and none
  of these checks looks for that.
- One language, one change per conversation, one shop's policy.

## Run it

```bash
pip install -e ".[dev,study]"
pytest -q                               # no model needed: a scripted one plays its part
python -m orderdesk.report              # the numbers of this page against the results files

./serve.sh                              # llama.cpp with the 2B on port 8080; the files and their SHA-256 are in data_spec/models.json
./serve.sh qwen3.5-4b-q4.gguf 8081      # the 4B, for the larger checks
python -m orderdesk.second_study        # whole conversations
python -m orderdesk.bench second        # change by change
python -m orderdesk.second_summary && python -m orderdesk.plotting && python -m orderdesk.demo
```

On two CPU cores, leave the second study running overnight. It can be stopped and resumed. Rounding differs between processors, so a few
conversations may turn out differently on another machine.

With the 2B running, `orderdesk chat` lets you be the customer in the terminal, with the set-up I would choose. `orderdesk serve` (after
`pip install -e ".[serve]"`) is the same agent behind a signed webhook in the format of WhatsApp Business, with an inbox for the support team
and a record of every decision. It hasn't been connected to a real channel.

## Use it on your own agent

[`agent-release-check`](skills/agent-release-check/SKILL.md) is the method as a skill, with a [gate](skills/agent-release-check/scripts/gate.py)
that needs nothing but Python. It fails an agent that makes too many wrong changes, and since this study it also fails one that avoids them
by refusing to work. With its default limits it says no to the agent of this page too: with rules + confirmation it solves 71% of the
conversations, and the minimum is 80%. I would not put this 2B agent in front of customers.

## Data and licence

Code under [MIT](LICENSE). The shop, its orders and all the conversations are synthetic. The models are Qwen3.5 2B and 4B (Apache 2.0), pinned
by revision and SHA-256 in [`data_spec/models.json`](data_spec/models.json). The fonts of the demo are Barlow (SIL Open Font License).

Alejandro Montejo de Luna
