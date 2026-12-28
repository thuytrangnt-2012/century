# Tokens before and after cleaning the context

Model `claude-haiku-5-5`, the same 8 failed tests, the same order.

| Variant | Calls | Input tokens, total | Input tokens, largest call | Context chars, total | Context chars, largest | Correct verdicts |
|---|---|---|---|---|---|---|
| A: preload everything (before) | 9 | 381,684 | 63,509 | 474,770 | 62,735 | 7/8 |
| B: load on demand | 16 | 496,774 | 60,520 | 506,721 | 63,669 | 8/8 |
| C: on demand, drop old results, decisions in a file (after) | 16 | 103,155 | 11,721 | 57,955 | 7,208 | 8/8 |

## Input tokens per step

| Step | A | B | C |
|---|---|---|---|
| 1 | 24,598 | 15,019 | 8,911 |
| 2 | 50,874 | 30,702 | 8,979 |
| 3 | 25,466 | 32,812 | 8,900 |
| 4 | 25,884 | 62,802 | 14,957 |
| 5 | 26,326 | 79,138 | 15,377 |
| 6 | 53,858 | 69,567 | 15,277 |
| 7 | 55,334 | 112,470 | 15,259 |
| 8 | 119,344 | 94,264 | 15,495 |

*Input tokens* are what the model service reported (fresh + cached) and include a fixed overhead per call from the CLI and the system prompt. *Context chars* is the conversation this program sent.
