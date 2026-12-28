# 0003: WhatsApp

Date: 2026-12-28. Status: accepted.

## Decision

- **Meta's official Cloud API**, one-to-one chats first. The group follows when Meta grants an Official Business Account. Not an unofficial library: automated messaging that way goes against WhatsApp's terms, and the number can be suspended.
- **The webhook runs apart from the API**, with one route. It is the only part that may be reached from the internet, and it shares a network with the tunnel; the other services do not.
- **Only signed notifications are read.** The signature is checked over the exact bytes received. Without the secrets the webhook does not start.
- **A reply is never sent twice.** It is tried again only when it was certainly not sent. When that is unclear, such as after a broken connection, the message is flagged for a person.
- **All one-to-one chats with our number are one `group`**, named by the phone number ID. A person's chat is answered by writing to the sender.
- **Real phone numbers live in `data/`**, which git ignores and Claude may not read.

## Why

- Meta repeats notifications for up to 7 days, so a repeat must change nothing. A message is saved once, by its WhatsApp ID.
- Meta accepting a reply does not mean that it arrives. It reports failures later, so the webhook listens for them.
- A reply that is missing can be fixed by a person. A bot that repeats itself in front of a client cannot be undone.

## Consequences

- Exactly one worker may run. A second one could take a reply that is being sent for one that was cut off, and flag it.
- Images, voice notes and every other kind of message are ignored for now, and only their kind is logged.
- The tunnel is for trials. A deployed bot needs an address of its own.
