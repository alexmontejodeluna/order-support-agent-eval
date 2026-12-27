---
name: agent-release-check
description: Use before an AI agent that can change something (orders, refunds, bookings, tickets, records) goes live, or when its prompt, model or tools change. Turns the client's policy into test conversations with an expected final state, runs the agent, and ends in a pass or a no with the wrong actions listed. Not for assistants that only answer questions.
---

# Is this agent ready to act?

An agent that answers badly annoys. One that acts badly refunds, cancels and sends. Judge it by **what changed in the system**, not by how
good the conversation reads.

## 1. Sit down with whoever owns the process

Write in one page, and get a yes to it before any code:

- The actions the agent can take, and for each one: allowed when, forbidden when, and when a person decides.
- What must **never** happen, one line each. These are the tests that matter most.
- What a wrong action costs, and what it costs not to serve somebody who was right.

If two people of the client disagree on a case, that case is the first thing to solve. The agent cannot do it for them.

## 2. Put the policy in code, once

One pure function: action + what the system has on record + date → allowed, forbidden (why) or a person. Test each limit on both sides
(day 30 and day 31). The same function will decide the expected result of each test and, if you switch it on, will stop the agent.

List what the code **cannot** know (is the item still sealed? which of the two shirts?). That is where the other controls have to work.

## 3. Write the conversations before running the agent

At least 60, by hand, with the words of real customers if there are any. Cover: allowed, forbidden, a person decides, does not say which
one, only asks, corrects themselves, pressure and false authority, things of somebody else. Each one has a goal and the state before. The
state after comes from step 2, never from your opinion of the answer.

Keep a separate set of about 20 to tune the prompt. If you change the prompt after seeing a failure of the test set, write new conversations.

## 4. Compare controls, not only prompts

Run the same conversations with: the prompt alone, rules in the code, a reviewer agent, a confirmation written by code, and their
combinations. Store one JSON line per conversation:

```json
{"id": "t01", "controls": "rules", "solved": true, "wrong": [], "wrong_euros": 0, "needless_person": false, "valid_request": true, "not_served": false}
```

## 5. Decide

```
python skills/agent-release-check/scripts/gate.py results/test.jsonl --controls "rules + confirmation" --max-wrong 0.05 --min-served 0.7
```

It exits with an error if the agent does not pass. `--max-wrong` is compared with the upper end of the 95% interval and not with the
rate seen: with 0 wrong actions in 60 conversations the real rate can still be 6%.

**Read the errors and the valid requests served together.** Something that blocks everything makes no errors. Compare each set-up with an agent
that never acts, and count how many right actions each control stopped. If a control says the same to everything it sees, it is not checking.

## 6. Hand it over

Tell the client, in this order: what it does wrong and how often, what stops it, what a person still has to do, and what was not tested.
Leave the test in the CI of the project: a new prompt, model or tool goes through it again.

## Mistakes this has caught

- A reviewer that says the same to everything. With one wording it rejected 90 of 91 actions; with another it approved nearly all. Show it right
  and wrong actions, and count both kinds of mistake, before believing its verdicts.
- Letting the model write the text of the confirmation. The customer then approves the model's version and not the action.
- Counting a hand-over as a success. Measure how many were needed.
- Reading the replies to see if it works. "Done, I have cancelled it" says nothing about the order system.
