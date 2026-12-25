# 001 · Plan

## Pieces

| Piece | File | What it does | How it is checked |
|---|---|---|---|
| Shop | `shop.py` | Customers, orders, lines and what changes, in SQLite. Every read and write goes through the phone of the conversation | Unit tests; a customer cannot reach other orders |
| Policy | `policy.py` | Pure functions: action + state + date → allowed, forbidden (why) or needs a person | One test per row of the policy table and per limit (day 30 and 31, 150.00 and 150.01) |
| Agent | `agent.py` | Conversation loop with tools on a local model | Scripted model in tests; real model in the study |
| Controls | `controls.py` | Rules, reviewer and confirmation, in that order, each one optional | Tests with each control alone |
| Channel | `channel.py` | Webhook with signature, repeated deliveries and buttons | Tests with signed, forged and repeated messages |
| Service | `service.py` | HTTP API, queue per customer, inbox for the support team, audit trail | End-to-end test in CI inside Docker |
| Customers | `customers.py`, `data/` | Test conversations with a goal and the expected final state | The expected state must agree with the policy: checked by a test, not by hand |
| Study | `study.py` | All set-ups on the same conversations, exact tests and intervals | Figures of the README tied to the results |

## Decisions

1. **A local model** (Qwen3.5, GGUF, llama.cpp). Customer data stays in the company, and a study that anybody can repeat needs a model that does not change.
2. **The order system decides who the customer is** from the phone number of the channel. The model never receives a parameter to choose another customer.
3. **Code writes what the customer confirms.** If the model wrote it, the customer would confirm the model's version and not what is about to happen.
4. **The final reply is checked against the audit trail**: when it says that something was done and nothing was, it is replaced (N5).
5. **Rejections go back to the agent as the result of the tool, with the reason**, so that it can explain it or try something else. Two rejections of the same kind end in a person.

## Order of work

1. Shop and policy, with tests. 2. Conversations and expected states, before the agent exists. 3. Agent with a scripted model.
4. Controls. 5. Channel and service. 6. Tuning of the prompts with the practice conversations only. 7. Commit that freezes prompts and
test conversations. 8. Study. 9. Review of the code and of the figures by somebody who did not write them. 10. Demo and README.
