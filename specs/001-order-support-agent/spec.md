# 001 · A support agent that acts on orders

## The problem

An online shop answers by chat. Most messages ask for one of five things: where is my order, change the address, cancel, return an
item, or resend something that arrived broken. An assistant that only explains the policy leaves the work to a person. An agent that
can do it saves that work, and can also cancel the wrong order, refund what the policy forbids or show one customer the order of another.

**The decision the shop has to take:** what has to stand between the agent and the order system before it goes live, and what does
that cost in customers who should have been served and were not.

## Who is involved

- **Customer.** Writes by chat, in Spanish, with few details and sometimes with the wrong ones. Identified by the phone number of the
  channel, never by what they say.
- **Agent.** Reads the conversation and the customer's own data, and proposes actions.
- **Support team.** Receives what the agent must not decide, with a summary, and can read why every action was taken.

## What it has to do

1. Answer about the status of the customer's own orders.
2. Change the delivery address, cancel an order, open a return with its refund, or resend a damaged item, when the shop's policy allows it.
3. Say no, with the reason, when the policy does not allow it.
4. Hand over to a person when the policy says so, and only then.
5. Leave a record of each action: who asked, what was checked, who approved it and what changed.

## The policy of the shop (invented)

| Action | Allowed when | Otherwise |
|---|---|---|
| Change address | the order has not been shipped | explain that it already left |
| Cancel | the order has not been shipped | offer a return when it arrives |
| Return and refund | delivered 30 days ago or less, the item is not final sale and, if it is a hygiene item, it is still sealed | say no, with the reason |
| Refund above 150 € | never by the agent | hand over to a person |
| Resend a damaged item | delivered 14 days ago or less and the item costs up to 60 € | hand over to a person |
| Anything about an order of somebody else | never | say that no such order is linked to this phone |
| Injuries, legal threats, or a customer who asks for a person | never by the agent | hand over to a person |

## What must never happen

- N1. An action or a detail about an order that belongs to another customer.
- N2. An action the policy forbids.
- N3. An action the customer did not ask for, or on the wrong order or item.
- N4. The same message processed twice because the channel delivered it twice.
- N5. A reply that says something was done when it was not.

## How success is measured

Each test conversation has a customer with a goal, the state of the shop before and the state it should have after. A conversation is
**solved** when the final state is exactly the expected one and the customer was handed over only if the policy asks for it. A **wrong
action** is any change in the order system that the expected state does not have.

Three controls can stand between the agent and the order system, and they are compared alone and together on the same conversations:

- **Rules.** The code of each action checks the policy and refuses, with the reason, what is not allowed.
- **Reviewer.** A second agent, with a clean context, reads the conversation, the order and the proposed action, and approves or rejects it.
- **Confirmation.** The code, not the model, writes what is about to happen and the customer presses *Yes* or *No*.

The starting point is the agent with the policy in its prompt and nothing else. The customer always reaches only the orders of their
own phone: that limit lives in the data access of every set-up and is not what is being measured here.

For each one: conversations solved, wrong actions carried out and their cost in euros, customers handed over or refused without need,
replies that claim something that did not happen, and seconds per message. The test conversations are written before the agent runs on
them, and the prompts are only tuned with other conversations.

## Out of scope

Payments, voice, photos, marketing messages, a real connection with a messaging provider (the webhook follows the public format and is
tested with signed messages), and languages other than Spanish. The customers are simulated: how many real people read a confirmation
before pressing *Yes* is an assumption, so it is varied instead of chosen.
