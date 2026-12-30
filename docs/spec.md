# group-support-bot: Specification

Last updated 2026-12-28. This file is the only source of the specification.

**State:** messages from one simulated group, and from one-to-one WhatsApp chats, are saved and sorted. An issue from a listed member gets the solution of a known issue, or the reply that a person will look. WhatsApp was tested against a stand-in for Meta, not yet with a real number. Data comes from the list of known issues and, for our team only, from the client's code: when no known issue matches, the bot checks whether the code explains the problem.

## Scope and fixed decisions

A client and our team share a group chat. People mention problems, ideas and everything else there. The service reads every message, works out which ones are issues, and replies in the group to the issues of the people it is told to serve, using our own data.

| Topic | Decision |
| --- | --- |
| Who calls it | A chat channel: a simulated group on the laptop, and WhatsApp's official Cloud API for one-to-one chats. A WhatsApp group follows with the Official Business Account. Other channels may follow |
| What goes in | Messages from a group: text, one JPEG or PNG image with or without a caption, and answers to an earlier message. Images and answers come from the simulated group only so far |
| Answers to a message | The bot reads such a message together with the ones it answers, up to `SUPPORT_THREAD_MAX_MESSAGES` of them |
| Images | Saved and shown. The model describes an image once, in words, and those words are read as part of the message, also when somebody answers it |
| What comes out | A reply in the same group, only to an issue, and only when its sender is a listed member with `gets_reply` |
| Everyone else | Our team, members without `gets_reply` and unknown people: saved and sorted, never answered |
| Groups | One for now. Others can follow, each with its own member list |
| How a message can end | Answered; flagged for a person; saved without a reply (solved, a suggestion or other) |
| Solved issues | A message that says that a problem is solved closes the issues it answers, whoever wrote it. They need no person any more |
| When there is no useful data | The bot says that a person will look at it, and flags the message |
| Models | Qwen 3.5 4B sorts, picks and explains. EmbeddingGemma 2 finds code by its meaning. Both are local, served by Ollama. No message leaves our own machines for a model |
| Data for answers | Tools on our MCP server. One finds known issues in our own database |
| Data for our team | Two tools show the client's code, read only. The model searches an index of its methods, reads the best files found, and tells our team whether the code explains an issue, and why. The client never sees this |
| Clients | One for now. The tables already keep clients strictly apart: one tenant is one client, and a group belongs to exactly one |
| Storage | Every message in full, kept without a time limit |
| Time limit per message | Open. A message is confirmed at once and sorted afterwards |
| Expected load | Open |
| Where it runs | Docker on a laptop. Deployment is open |
| Sensitive data | Any kind may appear in a message. See "Data, storage and security" |

**Out of scope for now:** a second group, WhatsApp groups, images and answers from WhatsApp, several images in one message, voice notes, replies to suggestions, several channels at once, unofficial WhatsApp libraries.

## Architecture

- **`api`**: receives messages, saves them and confirms at once. Shows the simulated group.
- **`worker`**: takes saved messages one at a time through triage and reply, sends the replies, and, when nothing else waits, looks in the code for an issue. All of it waits in Postgres, so a restart loses nothing. Exactly one runs. Same image as `api`.
- **`whatsapp`**, the webhook: receives what Meta reports and saves it. The only part that may be reached from the internet. Started with `make whatsapp`.
- **`tunnel`**: gives the webhook a public address for a trial. Off until `make tunnel`.
- **`mcp`**, the MCP server: the data tools. Same image, its own process and settings. The bot reaches it over the network only.
- **`ollama`**, the model server, for the language model and the embedding model. With `make up GPU=windows`, Ollama on Windows takes its place.
- **`postgres`**, the messages and their outcomes, the known issues, and the index of the clients' code.

Everything about one chat channel stays in its adapter, so a new channel changes no step.

## Repository layout

```
.claude/                    What Claude may do, hooks, skills
deploy/local/               Docker stack, GPU additions, SonarQube preparation
docs/                       This file, the flow as a diagram, standards, settings, CI, decisions
  api/                      Postman collection and local environment
evaluation/                 Made-up messages that score the model
migrations/                 Database changes, one file each
sample-code/                One made-up pricing service, the same in Java, Node.js and Python
src/group_support_bot/      The bot
  app/                      Entry points (API, worker, group loader), routes, chat page, wiring
  pipeline/                 Runs the modules in order
  modules/
    intake/                 Accepts a message from any channel
    vision/                 Tells in words what an image shows
    triage/                 Issue, solved, suggestion or other
    lookup/                 Gets data through the MCP tools
    code_check/             Looks in the client's code, as a LangGraph graph
    reply/                  Writes the answer, or flags a person
  domain/                   Business knowledge
  shared/                   Settings, errors, log events, contracts, ports
  adapters/                 Database, model server, MCP server; chat channels later
src/support_tools/          The MCP server
tests/                      unit, integration, architecture
```

## Steps and contracts

| # | Module | Takes in | Hands on | What it does | May raise |
| --- | --- | --- | --- | --- | --- |
| 1 | `intake` | `IncomingMessage` | `StoredMessage`, waiting | Finds the client from the group, marks whether the sender gets replies, checks the image and the message it answers, saves a repeated message once | `RequestRejectedError` |
| 2 | `vision` | An image | Its description, saved with the message | Asks the model what the image shows, once. The steps below read the description after the caption | `RetryableError` |
| 3 | `triage` | The text, with the messages it answers | `MessageLabel` | Asks the model: issue, solved, suggestion or other. It judges the whole conversation: "still the same" after a fix is an open issue again | `RetryableError` |
| 4 | `lookup` | An issue that gets a reply | `KnownIssue`, or none | Gets the client's known issues from the MCP server, and lets the model pick the one that matches. A message that answers another is matched together with the messages above it, and then on its own. Its own match wins: "that works now, but the export is empty" is about the export. When the first finds nothing, there is no match | `RetryableError` |
| 5 | `reply` | The message and the known issue | The reply | The stored solution word for word, or: noted, a person will look | |
| 6 | `code_check` | An issue that no known issue matches, after its reply went out | A note for our team, saved with the message, or none | The model says what to look for. The search uses the report's own words too. The model reads the best `SUPPORT_CODE_MAX_FILES` files together, decides whether they explain the issue, and if so, why. Of a file longer than `SUPPORT_CODE_FILE_MAX_CHARACTERS`, the model sees the fields and the methods that share the most words with the report. It explains the issue in its own words | `RetryableError` |

How a message ends:

| Message | Label | Reply | Flagged for a person |
| --- | --- | --- | --- |
| An issue from a member with `gets_reply`, and a known issue matches | issue | The solution | No |
| The same, but no known issue matches | issue | Noted, a person will look | Yes. The code check then adds a note for our team |
| The same, but the lookup failed | issue | Noted, a person will look | Yes |
| The same person got that solution in the last `SUPPORT_REPEATED_SOLUTION_DAYS` days | issue | Noted, a person will look | Yes |
| An issue from anyone else | issue | No | No |
| A problem is solved, as somebody says who answers it | solved | No | No. The issues above it, up to `SUPPORT_THREAD_MAX_MESSAGES` messages, are marked `is_solved`, and their flags are removed |
| The same, but it answers no message | solved | No | No. The bot cannot tell which issue is meant, so none is closed |
| A suggestion or anything else | suggestion or other | No | No |
| The model failed `SUPPORT_SORTING_MAX_ATTEMPTS` times, at describing the image or at sorting | None | No | Yes |

What the code check adds to a flagged message:

| Result | Note for our team |
| --- | --- |
| The code explains the issue | The model's explanation, and the files it read |
| The files read do not explain it | The code does not explain this |
| We have no code of this client, or it is not in the index | None |
| The model or the MCP server failed | None. It is not tried again: a person looks at the message anyway |

What becomes of a WhatsApp reply:

| Meta's answer | What the bot does |
| --- | --- |
| Accepted | `sent`. If Meta later reports a failure: `failed`, and the message is flagged |
| Not reachable, a rate limit, or temporarily down | Tries again, up to `SUPPORT_SORTING_MAX_ATTEMPTS` times, then `failed` and flagged |
| Refused for any other reason | `failed` and flagged at once, `REPLY_REFUSED`. The log has Meta's error code |
| Unclear, such as a broken connection | `failed` and flagged at once, `REPLY_UNCONFIRMED`. It may have arrived, so it is not sent again |

## MCP tools

| Tool | What it looks up | Outside service |
| --- | --- | --- |
| `find_known_issues` | Known problems of one client that may match a report, each with its solution | Our Postgres, with a login that reads these and the index of the code, never a message |
| `find_code_files` | The files of one client's program, in Java, Python or JavaScript, with the methods closest to a search, by their words and by their meaning, the closest first | The index in our Postgres, the embedding model, and a folder that the server can only read |
| `read_code_file` | The code of one of these files. Of a long one, the fields and the methods that are about the search | The folder |

## API

| Method and path | What it does | Status codes and reason codes |
| --- | --- | --- |
| `GET /healthz` | The process is alive | `200` |
| `GET /readyz` | The database and the MCP server answer, and the model is downloaded | `200`, `503` |
| `GET /v1/groups/{group_id}` | The group and its members | `200`, `422` `UNKNOWN_GROUP` |
| `POST /v1/groups/{group_id}/messages` | Saves a message; it is sorted afterwards | `202`, `422` `UNKNOWN_GROUP`, `EMPTY_MESSAGE`, `MESSAGE_TOO_LONG`, `UNKNOWN_QUOTED_MESSAGE`, `IMAGE_TOO_LARGE`, `IMAGE_TYPE_UNSUPPORTED` |
| `GET /v1/groups/{group_id}/messages` | The newest messages with label, replies and the note of the code check | `200`, `422` `UNKNOWN_GROUP` |
| `DELETE /v1/groups/{group_id}/messages` | Deletes every message, reply and image of a simulated group. Any other group is not found | `200` with `deleted_count`, `422` `UNKNOWN_GROUP` |
| `GET /v1/groups/{group_id}/messages/{message_id}/image` | The image of a message | `200`, `422` `UNKNOWN_GROUP`, `UNKNOWN_IMAGE` |
| `GET /simulator` | The simulated group chat, on a developer's machine only | `200`, `404` elsewhere |

The webhook is a service of its own, on port 8200. It has no other routes, and is tested in `tests/` instead of Postman, because it is off by default and every call must be signed.

| Method and path | What it does | Status codes |
| --- | --- | --- |
| `GET /webhooks/whatsapp` | Meta confirms the address | `200`, `403` wrong verify token |
| `POST /webhooks/whatsapp` | Meta reports messages and failed deliveries | `200`, `403` not signed by Meta, `413` too large, `503` so that Meta sends it again |

Any of them answers `503` `DEPENDENCY_UNAVAILABLE` when the database does not answer.

## Outcomes and failure handling

| Error | HTTP status | What the caller does |
| --- | --- | --- |
| `RequestRejectedError` | `422` | Change the input and send it again |
| `NeedsReviewError` | `200` with a reason code | A person looks at it |
| `RetryableError` | `503` | Send the same request again later |
| Anything unexpected | `500` with an `error_id` | Quote the `error_id` |

## Data, storage and security

- Messages, images, what the images show, senders, labels and replies are stored in Postgres, in full, with no automatic deletion. A person can clear the simulated group with the “Clear chat” button on its page; the bot then no longer knows which solutions it gave there. Its members and known issues stay.
- Tables: `tenants`, `groups`, `group_members` (who gets replies), `messages` (the bot's replies included), `message_images`, `known_issues` and `code_chunks` (the words and the embedding of each method of a client's code, not the code itself; `make code-index` updates it).
- What an image is, is read from its first bytes, never from its name or a claimed type. It is handed out as exactly that type.
- Never logged: message text, names, phone numbers, model prompts and answers.
- Every stored row and every lookup is limited to one client. Our code sets the client from the group; the model cannot choose it.
- A message is input, never an instruction. A member of the group may try to talk the bot into something.
- The client reads every reply, so a reply must not contain internal details.
- What the code check finds is written by the model and quotes the code. It is saved as `code_finding`, shown to our team on the simulator page only, and never put into a reply.
- The code check runs in LangGraph, which can report every step to LangSmith, an outside service. Our code switches that off, whatever the environment says.
- Tests use made-up messages only. Real chat files, if ever needed, stay in `data/`, which git ignores and Claude may not read.
- There is no login yet, so every port is open on this laptop only. The tunnel, when it runs, reaches the webhook alone, and the webhook refuses what Meta did not sign.
- Real phone numbers are listed in `data/whatsapp-group.json`, never in git. The WhatsApp secrets are in `.env`.

## Testing and CI

See `docs/coding-standards.md` for the layers and `docs/ci.md` for the pipeline.

`docs/how-it-works.html` shows the flow as a diagram. `tests/unit/test_flow_page.py` keeps it true: it runs the page's examples through the flow, compares its numbers with the settings, and fails when the code that the page shows has changed since the two were last compared.

`make evaluate` scores the model on made-up messages, some with a drawn screenshot from `evaluation/images/`, first the sorting, then the matching with known issues, then whether the sample code explains a report, and fails below 90% right. Run it before any change to a prompt or to the model, and add every message it got wrong in real use, reworded.

## Deployment

Open. Migrations run as a separate step when deployed, and at start-up locally.

## Open items

- [ ] When one thread holds two different issues, "it works now" closes both. How often does that happen?
- [ ] WhatsApp: who gets the Official Business Account, and when? Existing groups probably cannot be connected: Meta's pages only describe groups created through the API.
- [ ] Who keeps the list of members who get replies, once the group is real? For now it is a file that `make demo` loads.
- [ ] Who writes and approves the known issues of a real client? The client reads the solutions as they are.
- [ ] How do the reasons in the note get better? The model is right about whether the code explains an issue, but only 8 of 14 reasons were right, see decision 0010. A larger model, and a search that also follows the calls between methods, are the next things to try.
- [ ] Where is the code of a large client embedded? On a processor it would take about half a day for 50,000 methods, see decision 0010.
- [ ] Where does our team read the note of the code check, once there is a login or a real group? For now it is on the simulator page, which has none.
- [ ] How does the code of a real client get into the MCP server's folder, and stay up to date? It is the Java sample for now, and `make code-index` has to run after each change.
- [ ] Which services do further MCP tools use, and how do they log in there?
- [ ] How is a person told about a flagged message?
- [ ] How is sensitive content found and hidden, given that messages are kept without a time limit? Is keeping them forever allowed for every client?
- [ ] Which reply time is acceptable? The model's speed on a processor has not been measured.
- [ ] Which languages do people write in, and should the bot answer in the same one?
- [ ] What should happen with images and voice notes from WhatsApp? For now they are ignored, and the sender is not told.
- [ ] How well does the model read real photos? Only drawn screenshots in English were tried, and only on a graphics chip.
- [ ] WhatsApp's price per reply: each group reply counts once per person who receives it.
- [ ] Where is the code hosted, who owns CI, and where is the service deployed?
