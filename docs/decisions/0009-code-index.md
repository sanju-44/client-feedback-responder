# 0009: An index of the client's code

Date: 2026-12-29. Status: accepted. Changes the search of decision 0008.

## Decision

- **A search looks in an index in Postgres**, the table `code_chunks`, instead of reading every file each time.
- **The code is split by method**, with [tree-sitter](https://tree-sitter.github.io). Each method is one chunk, with the comment above it. What is around the methods, such as fields, is another one.
- **The index holds words, not the code.** The code stays in its folder, and is read from there.
- **`make code-index` updates it**, and `make demo` runs that. Only files that changed are written again. Code that is not in the index counts as no code, so that the note is missing instead of wrong.
- **The search uses the report's own words** beside those of the model.
- **Of a file longer than `SUPPORT_CODE_FILE_MAX_CHARACTERS`, the model sees what is around the methods, and the methods that share the most words with the report.** Before, it saw the beginning of the file.
- **No search by meaning yet.** It needs an embedding model. The person chose EmbeddingGemma 2, which comes as a step of its own.

## Why

Tried on the 14 reports that the sample code explains, alone and among 2,303 files of Java's own source (42 MB). They need 16 files.

| Among 2,329 files | Reading every file | The index |
| --- | --- | --- |
| Time for one search | about 4 s | about 0.1 s |
| Needed files in the first 8 found, with the model's words | 6 of 16 | 7 of 16 |
| The same, with the report's words too | 10 of 16 | 9 of 16 |

- **The index makes the search faster, not better.** The report's words do find more. In the sample alone, with 26 files, they find 14 of 16 instead of 12.
- **More than half of the 2,329 files are longer than 5,000 characters**, so their beginning is often not the part that matters.
- **Tree-sitter** reads code that does not compile, takes little time, and has grammars for Python and JavaScript too. Counting braces ourselves goes wrong with texts and comments.
- **Postgres**, because it is there already, and because each copy of the MCP server must find the same.

## How well it works

Scored again on the 21 made-up reports of decision 0008, with the sample code and Qwen 3.5 4B on a processor.

- **Whether the code explains the issue: 21 of 21 right**, as before.
- **Why, in the explanation: 5 of 14 right**, read by hand, and 6 before. In 9 of the 14, the model did not open the file that decides, although the search had mostly listed it. Of the 5 where it did, 3 reasons were right and 2 half right. So picking the file is the weak step.
- **About 108 seconds for one report on average**, 71 before. The model opened 27 files instead of 22, and had a quarter more to read.

## Consequences

- The first index of the 2,329 files took 40 seconds, and an update without changes 6.
- Somebody has to run `make code-index` when a client's code changes. A new file is not found before that. The log has `code.not_indexed` when a client has a folder but no index.
- The MCP server's login may now write, to `code_chunks` only. It still cannot read a message.
- A word counts by its first five letters, so "refused" finds "refuses", but "rates" does not find "rate". Other words for the same thing are not found.
- A client must exist before its code can be indexed: load its group first.
