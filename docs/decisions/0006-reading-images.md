# 0006: Reading what is in an image

Date: 2026-12-28. Status: accepted. Replaces "The bot does not look at images yet" in 0005.

## Decision

- **The model describes an image once, in words, and every later step reads those words** as part of the message. So an image counts in the message itself, in the known issue it is matched with, and in the replies to it.
- **The description is saved with the message.** Another attempt, or a reply to the image, does not look at it again.
- **An image without a caption is sorted like any other message.** It no longer goes to a person just because it has no text.
- **When the model cannot describe an image, a person is told** after the last attempt, even when there is a caption: it may say no more than "see this".
- **The model is told not to say what is absent.** "There are no errors" can make the next step take a photo of a working page for good news about a problem. The model still says it now and then.

## Why

Both ways were tried on 16 made-up messages with screenshots, with Qwen 3.5 4B on an Intel Arc 140T. With the same wording of the prompts, each got 13 right, and a message took 3 to 12 seconds. So accuracy did not decide it, but this did:

- What the model sees can be read. All three mistakes of the description came from one phrase in it, and with better wording it got 15 right. The other way was not tried again with other wording.
- Known issues are ranked by the words they share with the message. An image without a caption has none.
- Several large images in one thread would not fit into `SUPPORT_MODEL_CONTEXT_TOKENS`. Their descriptions do.

## Consequences

- One more model call for a message with an image. On a processor it takes much longer than on a graphics chip; that was not measured.
- What the description leaves out is lost for the later steps.
- An image can hold text that is written for the model. The description is only text to sort: such an image may get a wrong label, but it can never change what the bot may do or write.
- The images in `evaluation/images/` are drawn screenshots. Photos of a screen, handwriting and other languages were not tried.
