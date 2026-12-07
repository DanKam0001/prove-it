# Prove It: project guidelines

## Data rules first (the GRID data licence; breaking one disqualifies the entry)

- Never commit a data file, a decompressed copy, an extract, a CSV of rounds, a cache or a database built from the
  GRID data. The round store is `local_data/rounds.sqlite` and stays gitignored.
- Stage files by name. Never `git add -A` or `git add .`. Run `git diff --cached --name-only` before every commit.
  `tests/test_licence.py` fails if a data-like file is tracked.
- `proof_results/` holds aggregates (rates, n, intervals, stamps, scores) and round references (series id, map,
  round number) only, never a round table.
- No GRID data goes to any model or outside service. A model may see claim text and the field list, never rows. The
  MCP server (`proveit/mcp_server.py`) returns counts only; keep it that way.
- Claims stay about teams, sides, agents and roles. No player-level claims, and never combine the data with outside
  data about a person.
- Do not commit a team or player list: names are read from the local store at run time.
- The data folder is `../stl-hackathon-2026-grid-starter` (`STL_DATA_DIR`). Read it only through Python streamed with
  `zstandard`; print counts and schemas, never raw lines. Ingest uses at most 2 workers.

## Running

- Python 3.12 in `.venv`; `pip install -r requirements.txt`.
- Tests: `python -m pytest -q`. They use the synthetic store in `tests/synth.py` and must pass without the data.
- Build the store: `python -m proveit.store.ingest --limit 100` (repeat until done; resumable), then
  `python -m proveit.store.derive`.
- App: `python -m proveit.app --port 8000`. MCP server: `python -m proveit.mcp_server` (stdio).
- Eval: `python -m proveit.eval` (cached) or `--cold` (needs the store; rewrites `eval/parse_cache.json`).
- Proof: `python -m proveit.proof` rewrites `proof_results/`. Rerun it after any change that moves a number, and
  commit the results with the change.

## How the code is laid out

- `rules.md` fixes every word meaning (quantifiers, buy thresholds, plant windows, sample floor, stamps). Change the
  rule there before the code; `derive` rebuilds the tables when its hash changes.
- `FIELDS.md` lists what exists per round. A claim may only use these fields; anything else is CAN'T OBSERVE with a
  reason, never a guess.
- `proveit/parse/` is a deterministic grammar: the same text gives the same readings. No model calls.
- `proveit/engine.py` turns a reading into one SELECT over `team_rounds` or `team_maps` with a `hit` column, and
  counts x of n, the Wilson 90% interval and the league base rate. `proveit/stamps.py` picks the stamp.
- `eval/hunches.jsonl` (public quotes verbatim, with URL and date; constructed lines marked) and `eval/labels.json`
  (from `eval/label_by_count.py`, counted from the raw feeds) are frozen. Do not edit a label to make a score pass.

## Adding a detector (a CAN'T OBSERVE "in the data, no detector yet" claim)

Follow the task file the app writes to `tasks/<claim-id>.md`:
1. Write the rule in `rules.md` first.
2. Add the per-round column in `proveit/store/derive.py`, from fields listed in `FIELDS.md`.
3. Add a synthetic test in `tests/` with one round where it happens and one where it does not.
4. Show the column for series 2972913 in `fields_check.sql`.
5. Map the claim's words to the new measure in `proveit/parse/`, run `python -m proveit.eval --cold`, and commit the
   new parse cache. The eval must not get worse (`--no-worse-than proof_results/eval.json`).

## Style

- Match the surrounding code: short docstrings that say why, few comments, plain names.
- Text on the sheet is plain words a coach reads: say what was counted, not how.
- Every failure becomes a card with a reason (DATA ERROR, CAN'T OBSERVE, TOO FEW ROUNDS), never a stack trace.
