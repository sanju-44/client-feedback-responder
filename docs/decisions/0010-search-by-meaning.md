# 0010: Finding code by its meaning, and reading the best files

Date: 2026-12-29. Status: accepted. Adds to the index of decision 0009, and changes the steps of decision 0008.

## Decision

- **A search finds code by its words and by its meaning**, and merges the two lists. A file near the top of both comes first ([reciprocal rank fusion](https://plg.uwaterloo.ca/~gvcormac/cormacksigir09-rrf.pdf)).
- **EmbeddingGemma 2 turns code and questions into lists of numbers** (embeddings), which are close to each other when the meaning is similar. The person chose it. Ollama serves it, as the text-only build with 270 million parameters.
- **The embeddings are in Postgres**, in the table `code_chunks`, compared by [pgvector](https://github.com/pgvector/pgvector). The local stack uses pgvector's Postgres image.
- **`make code-index` embeds only what is new.** Each file is saved at once, so a run that stops can go on later.
- **A method longer than `TOOLS_CODE_CHUNK_MAX_CHARACTERS` becomes several chunks**, so that nothing is left out.
- **The model no longer picks a file.** It reads the best `SUPPORT_CODE_MAX_FILES` files together. With that, the check is no longer a loop: search, read, decide, explain. It stays in LangGraph, which the person chose, for steps such as following calls.
- **Whether and why are two questions**, both asked after the same code.

## Why

The 14 reports that the sample code explains need 16 files. How many of them the search finds:

| | In the first 3 | In the first 8 |
| --- | --- | --- |
| 26 files, by words | 8 | 14 |
| 26 files, by meaning | 9 | 15 |
| 26 files, both | 10 | 16 |
| Among 600 other files, by words | 4 | 12 |
| Among 600 other files, by meaning | 9 | 15 |
| Among 600 other files, both | 11 | 15 |

The other files are from Java's own source. Code of a real client is more alike, so the difference may be smaller there.

- **EmbeddingGemma 2**, because it is small (304 MB), has the Apache 2.0 licence, and does well on code in [Google's own test](https://gemma.ai/models/embeddinggemma/model-card-v2/). The card names no programming languages. Jina's code model may not be used commercially.
- **No index on the embeddings:** comparing all of 50,000 chunks takes about 0.3 seconds, and finds exactly the closest ones.

Then the steps after the search, on the 21 made-up reports, with Qwen 3.5 4B on a processor:

| | Yes or no | Reasons right, of 14 | Time for one report |
| --- | --- | --- | --- |
| Search by words, the model picks a file (decision 0009) | 21 of 21 | 5 | 108 s |
| Search by meaning, the model picks a file | 7 of the 8 tried | not counted | not counted |
| Best 4 files, one question: explain it, or answer NONE | 7 of the 19 tried | not counted | not counted |
| Best 4 files, two questions | 21 of 21 | 8, and 3 half right | 82 s |

- **Picking was the weak step.** For a gold customer's discount, the search put the two right files first, and the model took the third, about percentages.
- **As one question, it answered NONE nearly always**, also with the rule in view.
- **More files did not help** in the one report tried: with 6, it overlooked the tax rates that it had in view.
- **Three reasons are wrong**, and for all three the file with the rule was not among the best 4.

## Consequences

- **The first index is slow on a processor:** about 26 seconds for the sample's 70 chunks. A program with 50,000 chunks would take about half a day. A graphics card helps, and later runs embed only what changed.
- The model stays in memory and takes up to 1 GB more.
- `make model` downloads two models now. Without the second one, there is no note, and the log has `tool.failed`.
- The search by meaning always finds something, also for a report that has nothing to do with the code. The language model has to refuse it, which takes about a minute. How close the best match is does not tell: an unrelated report came closer than a related one.
- The number of values, 768, is part of the table. Another model may need a migration, and its own way of asking in `embedding_model.py`.
- Of a long file, the methods to show are still picked by their words.
- pgvector's image sorts text in another order than the one before. The migration builds every index again for that.
