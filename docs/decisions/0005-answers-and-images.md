# 0005: Answers to a message, and images

Date: 2026-12-28. Status: accepted, except that the bot now looks at images: see 0006.

## Decision

- **A message that answers another is read together with it.** The model gets up to `SUPPORT_THREAD_MAX_MESSAGES` messages above it, as background. A message that answers nothing is shown to the model exactly as before.
- **Known issues are matched twice for such a message**: together with the messages above it, and then on its own. No match in the first means no match. Otherwise its own match wins, and the first one counts only when it has none.
- **People may answer a message as often as they like; the bot still answers it once.** The database guards that, for the bot's replies only.
- **An image is stored in Postgres, in a table of its own**, so a list of messages stays small and no storage service is added.
- **The first bytes decide what an image is.** Only JPEG and PNG are accepted.
- **The bot does not look at images yet.** It goes by the caption. An image without one is flagged for a person.
- **An image travels as Base64 inside the JSON message.** A file upload would need one more dependency.

## Why

- "Still not working" says nothing without the message above it.
- The messages above it can also mislead. With "that works now, but the OTP does not come" under a solved export problem, the model picked the export again, which would send a wrong solution. Matching the new message alone corrects that. Alone is not enough either: "it stays blank" matched the empty export, although the message above it was about a search page.
- The model can take in images, but how long that takes and how often it is wrong has not been measured.

## Consequences

- A message that answers another takes three model calls instead of two when something matches.
- "The numbers are fine now, but printing cuts off a column" still matches the solved problem. The person who had it gets a person instead, because no solution is sent twice within `SUPPORT_REPEATED_SOLUTION_DAYS`. Someone else could get a solution that does not fit. The example is in `evaluation/`, so an improvement will show.
- WhatsApp also reports which message is being answered, and sends images. Its adapter leaves both out for now.
