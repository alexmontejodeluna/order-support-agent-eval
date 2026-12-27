# 002 · Who checks the agent when the rules cannot?

## Why there is a second study

In the first study a reviewing model took the wrong changes to zero, and the first version of the README called that safe. It had
rejected 90 of the 91 changes it was shown. With the rules alone, 14 of 80 conversations still ended in a wrong change, and most of those
had nothing to do with the policy: another order, an address nobody had written, a customer who had changed their mind.

**The question:** what tells apart a change that this customer has asked for from one that they have not, and what does each option cost
in customers who were right and did not get what they asked for?

## What is compared

| Check | What it looks at | Model calls |
|---|---|---|
| Evidence | Code. The address, the order and the "still sealed" must be in the customer's own words | 0 |
| Intent | A model reads the conversation and picks what kind of thing the customer wants. It is not shown the proposal | 1 |
| Reader | A model fills in the whole form (kind, order, item, address). It is not shown the proposal; code compares | 1 |
| Judge | A model sees the proposal and says whether the customer asked for it | 1 |
| Score | The same question in one token, using its probability | 1 |
| First reviewer | The one of the first study, as it was | 1 |
| Confirmation | The customer reads what is about to happen and presses Yes or No | 0 |

The models are Qwen3.5 2B and 4B. The agent is always the 2B.

## How it is measured

1. **Change by change.** Every change of the agent that gets past the rules is shown to every check. Two numbers for each: wrong changes
   stopped and right changes blocked. One without the other is not a result.
2. **Whole conversations.** The agent can recover from a "no": it is told why and can ask. What counts is the final state of the orders:
   wrong changes, valid requests served, people called without need and messages the customer had to write.
3. **Two customers.** The simulated customer reads the confirmation. One who presses Yes without reading ends up exactly like the same
   set-up without confirmation, so the two are the ends of the range for real people.
4. Two lines always go next to the results: a system that never acts, and one that lets everything through.

Design set: the 104 conversations of the first study. Measuring set: 150 new ones (`data/second.json`), written and committed before
the first check was coded. The author wrote both, so it is unseen by the checks but not by him.

## Decision rule, written before measuring

- A set-up is out if another one makes no more wrong changes and serves no fewer valid requests, and is better in one of the two.
- Among the rest, choose the one with fewest wrong changes that still serves at least 90% of the valid requests that the rules alone serve.
- A check that needs a model has to beat the check in code on the same conversations (paired test, p < 0.05). If it does not, it stays out.

## What is not tested

Real customers, other languages, more than one change per conversation, a model larger than 4B, or somebody who tries to break the checks
on purpose.

## What the design set showed (45 changes: 19 wrong, 26 right)

| Check | Wrong stopped | Right blocked |
|---|---|---|
| Evidence, in code | 13 | 3 |
| First reviewer, 2B / 4B | 19 / 8 | 26 / 14 |
| Judge, 2B / 4B | 2 / 16 | 0 / 3 |
| Reader, 2B / 4B | 16 / 15 | 12 / 9 |
| Intent, 2B / 4B | 5 / 6 | 0 / 0 |
| Evidence + intent, 2B / 4B | 16 / 17 | 3 / 3 |
| Evidence + judge 4B | 18 | 5 |

The thresholds of the score come from here (`data_spec/checks.json`). The set-ups that go to whole conversations are the ones in
`second_study.py`. Nothing changes after this commit until the second set has been measured.

## After measuring

- The decision rule is applied by `second_summary.decide`, not by hand. It gives **rules + confirmation** when customers read, and
  **rules + evidence + intent 4B** when they do not.
- One set-up was added after the freeze: rules + evidence + intent 4B + confirmation. It completes the pair with and without confirmation of
  the set-up chosen for customers who do not read, and it does not change the decision.
- Evidence + score 4B looked good change by change. It was not one of the frozen set-ups and it has not been run on whole conversations.
