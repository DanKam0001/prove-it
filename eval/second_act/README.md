# The second act: an LLM's scouting report, stamped line by line

The demo's first act is a hand-written scouting doc. The second is the kind of doc a coach now gets from a chat model:
ten confident tendencies about Cloud9 in VCT Americas 2025, written by a model from `prompt.txt` alone. Prove It pastes
it into the sheet exactly as written and stamps every line against the rounds.

| File | What it is |
|---|---|
| `prompt.txt` | The prompt, frozen before any report was made. Its SHA-256 is stored with the report. |
| `report.json` | The report: the model, the day, how it was made, the prompt's file and hash, and the text as written. Made once, never remade. Frozen 8 Dec 2026 (claude-sonnet-5-5). |

## What the model sees

`prompt.txt` and nothing else, as the only message. No field list, no round, no count, no stamp. No GRID data goes to
the model. The report is about the team as a whole; the prompt tells the model not to name or describe players.

## Making the report (once)

Prove It has no paid model. Either:

```
# any OpenAI-compatible endpoint, e.g. a local model server's /v1
set PROVEIT_LLM_URL=http://localhost:11434/v1
set PROVEIT_LLM_MODEL=<model name>
python -m proveit.second_act --generate
```

or paste `prompt.txt` into a chat model, save its reply as a text file, and freeze it with the model's name and the day:

```
python -m proveit.second_act --freeze reply.txt --model "<model as its maker names it>" --date 2026-12-08
```

`PROVEIT_LLM_KEY` is sent as a Bearer token only if set. `--generate` uses the endpoint's default sampling and records
that. Both refuse when `report.json` already exists, so a report is never quietly swapped for a better one.

## Stamping it

```
python -m proveit.second_act    # -> proof_results/second_act.json
python -m proveit.proof         # does the same when report.json exists, and adds it to SUMMARY.md
```

The check refuses if `prompt.txt` has changed since the report was made. In the local app, a "Load the LLM report"
button appears once a report is frozen; it pastes the report with its model, date and prompt file beside it. The hosted
copy has no second act.
