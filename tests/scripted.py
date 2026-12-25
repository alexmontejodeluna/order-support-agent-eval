"""A model that says what the test tells it to say."""


class Scripted:
    def __init__(self, *replies):
        self.replies, self.asked = list(replies), []

    def chat(self, messages, tools=None, schema=None, max_tokens=0):
        self.asked.append(messages)
        reply = self.replies.pop(0) if self.replies else "De acuerdo."
        base = {"content": "", "calls": [], "seconds": 0.0, "tokens": [0, 0]}
        if isinstance(reply, Exception):
            raise reply
        return {**base, "content": reply} if isinstance(reply, str) else {**base, "calls": [{"name": reply[0], "arguments": reply[1]}]}
