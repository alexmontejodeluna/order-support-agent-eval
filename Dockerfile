# Runs the test suite with a scripted model — no LLM, no GPU, no network needed.
FROM python:3.12-slim

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
COPY tests ./tests
COPY data ./data
COPY results/second-conversations.jsonl ./results/
COPY skills ./skills

RUN pip install --no-cache-dir -e ".[dev]"

CMD ["pytest", "-q"]
