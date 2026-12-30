# 0008: Looking in the client's code

Date: 2026-12-29. Status: accepted. The search changed with decision 0009, and the model no longer picks files since decision 0010. Decision 0011 adds Python and JavaScript.

## Decision

- **When no known issue matches, the bot checks whether the client's code explains the issue.** The result is a note for our own team, saved as `code_finding`. The reply to the client stays the same.
- **The model works in a LangGraph loop**: it says what to look for, picks one of the files found, reads it, and decides whether that explains the issue. If not, it searches again with the opened code in view, for at most `SUPPORT_CODE_MAX_FILES` files.
- **Two MCP tools, `find_code_files` and `read_code_file`, only read.** They never run the code. A file is opened only when it is in the client's own folder.
- **The check runs after the reply went out, and only when no message waits.** It takes from a few seconds to several minutes on a processor.
- **It is tried once.** A person looks at the message anyway.
- **Java only, for now**: the made-up program in `sample-code/java`, as the demo client's code.

## Why

- **The note never goes to the client.** The model writes it in its own words, so it can be wrong, and it quotes the code. "The model never writes a solution" and "no internal details in a reply" still hold.
- **LangGraph** is a new framework, which `CLAUDE.md` rules out otherwise. The person asked for it: the loop is expected to get more steps and more ways to look, such as following calls from one method to the next.
- **The model searches instead of choosing from the list of all files.** With 26 files in the list, it often followed a word such as "receipt" to the wrong file, and one pick took 20 to 25 seconds. Naming what to look for takes about 4. A long list would not fit the model for a larger program either.
- **A search result shows the line that matches best.** With only the file's description, the model took "a coupon can make the delivery free" for the rule about free delivery.
- **The model picks by number.** Asked for a file's name, it picked wrong ones.

## How well it works

Tried on 21 made-up reports with Qwen 3.5 4B on a processor, 2026-12-29. The prompts were tuned on 13 of them. The other 8 were written afterwards, and nothing was tuned on them.

- **Whether the code explains the issue: 21 of 21 right.** `make evaluate` checks this.
- **Why, in the explanation: 6 of 14 right**, read by hand: 4 of the first 8 and 2 of the 6 new ones. The others name a rule that is not the reason, leave out the value, or get it wrong. For two office chairs that are too heavy, it named the limit on the quantity.
- **About 70 seconds for one report on average**, from 4 seconds for one that has nothing to do with the code to more than 5 minutes for one that needed four files.

So the note is a hint on where to look, not an answer.

**Tried and left out:** reading up to 12 of the best matches together, 10,000 characters, instead of one file after another. On the first 8 reports it got 6 reasons right instead of 4. On the 6 new ones it got 1 instead of 2, and one explanation alone took about 100 seconds. The needed code was in view for most reports, so the small model seems to be the limit. A larger model is the next thing to try. Telling the model not to guess did not help either.

## Consequences

- LangGraph brings 21 packages. One of them, `langsmith`, can send every step to an outside service. `check_code` switches that off itself, whatever the environment says, and a test proves it.
- The search compares words. It finds nothing when the code uses other words. Since decision 0009 it uses an index; search by meaning may follow.
- Files without a comment at the top have no description, so they are harder to pick.
- A wrong explanation sounds as sure as a right one. The note says that it can be wrong and names the files it read, so that a person can check.
- `make evaluate` takes about 25 minutes longer on a processor.
