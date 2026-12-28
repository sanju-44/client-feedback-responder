# 0007: Solved issues

Date: 2026-12-28. Status: accepted.

## Decision

- **A fourth label, `solved`**, for a message that says that something works again or has been fixed. Before, such a message was `other`.
- **The model sorts a message by the whole conversation**: the message, what its image shows, and the messages it answers. For matching with a known issue it keeps the wording that puts the message first.
- **A `solved` message closes the issues above it**, at most `SUPPORT_THREAD_MAX_MESSAGES` messages up: they are marked `is_solved` and need no person any more. They stay labelled `issue`.
- **Anyone in the group can close an issue**, our own team too.
- **The bot does not answer a `solved` message.**
- **A closed issue is not opened again.** "Still the same" is an issue of its own, and is answered or flagged like any other.

## Why

- A flag that nobody removes makes the list of open issues useless.
- All issues in the thread are closed, not only the last one, because "still the same" and "me too" are issues about the same problem.
- Closing and saving the message happen in one database transaction, so an issue is never closed by a message that is then lost.

## Consequences

- When a thread holds two different issues, "it works now" closes both.
- "The login problem is gone", written without the Reply button, closes nothing.
- A wrong `solved` removes a flag. The prompt therefore names the good news that is not a fix, such as a plan to fix something. `make evaluate` has examples of both.
