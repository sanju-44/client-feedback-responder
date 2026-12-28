# 0002: Sorting messages

Date: 2026-12-28. Status: accepted.

## Decision

- **Save first, sort later.** The API saves a message and confirms at once. A separate worker sorts the saved messages one at a time.
- **Postgres is the queue.** A waiting message is a row with the status `waiting`. No queue service is added.
- **A list says who gets replies.** Only listed members with `gets_reply` are answered, and only for an issue. Unknown people are never answered.
- **The reply is a fixed text** until the MCP tools exist.
- **The model must pick from the labels.** Ollama enforces the shape of the answer, so a chat message cannot make it say anything else.
- **Ollama's own API**, not the common OpenAI format, because it can switch off the model's long thinking, which would be far too slow on a processor. Only `adapters/ollama_model.py` knows this.

## Why

- The model can take seconds per message, and a chat channel does not wait that long.
- One worker is enough for one group. Finishing a message is guarded in the database, so a message never gets two replies. Since 0003, exactly one worker may run.
- A small model without data would invent answers. A fixed text cannot.
