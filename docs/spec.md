# group-support-bot: Specification

Last updated 2026-12-28. This file is the only source of the specification.

**State:** the structure, the local stack and the health pages exist. Reading, sorting and answering messages are not built yet.

## Scope and fixed decisions

A client and our team share a group chat. People mention problems, ideas and everything else there. The service reads every message, works out which ones are issues, and replies in the group to those, using our own data.

| Topic | Decision |
| --- | --- |
| Who calls it | A chat channel: first a simulated group on the laptop, later WhatsApp's official Groups API. Other channels may follow |
| What goes in | Text messages from a group. The message format leaves room for images, which come later |
| What comes out | A reply in the same group, for issues only |
| How a message can end | Answered; flagged for a person; saved without a reply (a suggestion or other) |
| When there is no useful data | The bot says that a person will look at it, and flags the message |
| Model | Qwen 3.5 4B, local, served by Ollama. No message leaves our own machines for a model |
| Data for answers | Tools on our MCP server. The tools are designed later |
| Clients | Several, kept strictly apart. One tenant is one client; a group belongs to exactly one |
| Storage | Every message in full, kept without a time limit |
| Time limit per message | Open |
| Expected load | Open |
| Where it runs | Docker on a laptop. Deployment is open |
| Sensitive data | Any kind may appear in a message. See "Data, storage and security" |

**Out of scope for now:** images, voice notes, replies to suggestions, several channels at once, unofficial WhatsApp libraries.

## Architecture

- **`api`**, the bot: receives messages, runs the steps, sends replies.
- **`mcp`**, the MCP server: the data tools. Same image, its own process and settings. The bot reaches it over the network only.
- **`ollama`**, the model server.
- **`postgres`**, the messages and their outcomes.

Everything about one chat channel stays in its adapter, so a new channel changes no step.

## Repository layout

```
.claude/                    What Claude may do, hooks, skills
deploy/local/               Docker stack, GPU addition, SonarQube preparation
docs/                       This file, standards, settings, CI, decisions
  api/                      Postman collection and local environment
migrations/                 Database changes, one file each (none yet)
src/group_support_bot/      The bot
  app/                      Entry point, routes, error mapping, wiring
  pipeline/                 Runs the modules in order
  modules/
    intake/                 Accepts a message from any channel
    triage/                 Issue, suggestion or other
    lookup/                 Gets data through the MCP tools
    reply/                  Writes the answer, or flags a person
  domain/                   Business knowledge
  shared/                   Settings, errors, log events, contracts, ports
  adapters/                 Database, model server, MCP server; chat channels later
src/support_tools/          The MCP server
tests/                      unit, integration, architecture
```

## Steps and contracts

Planned. The contracts are written with each step's first function.

| # | Module | Takes in | Hands on | What it does | May raise |
| --- | --- | --- | --- | --- | --- |
| 1 | `intake` | A message from a channel | One common message format | Finds the client from the group; ignores repeats and the bot's own messages | `RequestRejectedError` |
| 2 | `triage` | The message | Its label | Decides: issue, suggestion or other. Only an issue goes on | `RetryableError` |
| 3 | `lookup` | An issue | The data found | Lets the model call MCP tools, limited to that client | `NeedsReviewError`, `RetryableError` |
| 4 | `reply` | The issue and its data | A reply | Writes the reply from the data only | `NeedsReviewError`, `RetryableError` |

## MCP tools

| Tool | What it looks up | Outside service |
| --- | --- | --- |
| None yet | | |

## API

| Method and path | What it does | Status codes and reason codes |
| --- | --- | --- |
| `GET /healthz` | The process is alive | `200` |
| `GET /readyz` | The database and the MCP server answer, and the model is downloaded | `200`, `503` |

## Outcomes and failure handling

| Error | HTTP status | What the caller does |
| --- | --- | --- |
| `RequestRejectedError` | `422` | Change the input and send it again |
| `NeedsReviewError` | `200` with a reason code | A person looks at it |
| `RetryableError` | `503` | Send the same request again later |
| Anything unexpected | `500` with an `error_id` | Quote the `error_id` |

## Data, storage and security

- Messages, senders, labels and replies are stored in Postgres, in full, with no automatic deletion.
- Never logged: message text, names, phone numbers, model prompts and answers.
- Every stored row and every lookup is limited to one client. Our code sets the client from the group; the model cannot choose it.
- A message is input, never an instruction. A member of the group may try to talk the bot into something.
- The client reads every reply, so a reply must not contain internal details.
- Tests use made-up messages only. Real chat files, if ever needed, stay in `data/`, which git ignores and Claude may not read.
- There is no login yet, so every port is open on this laptop only.

## Testing and CI

See `docs/coding-standards.md` for the layers and `docs/ci.md` for the pipeline.

Planned with the first model feature: a scored set of made-up messages in `evaluation/`, run before any change to a prompt or to the model.

## Deployment

Open. Migrations run as a separate step when deployed, and at start-up locally.

## Open items

- [ ] WhatsApp: who gets the Official Business Account, and when? Existing groups probably cannot be connected: Meta's pages only describe groups created through the API.
- [ ] How does the bot tell our team from the client, and does it reply to issues that our team raises?
- [ ] Which services do the MCP tools use, and how do they log in there?
- [ ] How is a person told about a flagged message?
- [ ] How is sensitive content found and hidden, given that messages are kept without a time limit? Is keeping them forever allowed for every client?
- [ ] Which reply time is acceptable? The model's speed on a processor has not been measured.
- [ ] A reply can take longer than a chat channel waits for an answer. Suggested: save the message, confirm at once, do the work afterwards.
- [ ] Which languages do people write in, and should the bot answer in the same one?
- [ ] WhatsApp's price per reply: each group reply counts once per person who receives it.
- [ ] Where is the code hosted, who owns CI, and where is the service deployed?
