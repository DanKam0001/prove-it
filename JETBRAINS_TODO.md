# JetBrains: what the code already does, and what needs the tools

The JetBrains licences need the hackathon registration. Everything below that needs a JetBrains tool is listed for
the coordinator. The code side of each item is built and tested.

## 0. Before anything
- [ ] Register for the hackathon, redeem the All Products and AI Ultimate codes, and confirm PyCharm, DataGrip, Air
      and Junie start with no card.
- [ ] Open this folder in PyCharm. Interpreter: `.venv\Scripts\python.exe`. Commit the shared parts of `.idea/`
      (run configurations, data source definitions without credentials), never `workspace.xml`.

## 1. Open in DataGrip
Built: the card's DataGrip button (`POST /api/datagrip`) writes `queries/<claim-id>.sql` with the team filled in, then
launches `datagrip64.exe` if it is on PATH or in the usual install folders (`proveit/app.py`, `find_datagrip`). If it
is not found, the card shows the file path instead.
- [ ] In DataGrip, add a SQLite data source on `local_data/rounds.sqlite` (read-only is enough).
- [ ] Run `fields_check.sql`: series 2972913 must give one row per played round, with plant site on every planted
      round and buy and winner on every round.
- [ ] Click the DataGrip button on the CONTRADICTED demo card; Run must return the same x and n as the card.
- [ ] Add a map chip on a card, rerun, and check the new n against the edited SQL in DataGrip.
- [ ] Commit the data source definition (`.idea/dataSources.xml`, no password: SQLite has none).

## 2. MCP server for Junie and AI Assistant
Built: `python -m proveit.mcp_server` (stdio). Tools: `list_fields`, `check_claim`, `count_rounds`, `run_sql`.
Every answer is a count, a rate or a stamp. `run_sql` reads only `team_rounds` and `team_maps`, returns counts per
group, and refuses to group by series, game or round. Tests: `tests/test_mcp.py`.
- [ ] Add it in Settings > Tools > AI Assistant > Model Context Protocol (and in Junie's MCP settings):
      command `.venv\Scripts\python.exe`, arguments `-m proveit.mcp_server`, working directory this folder.
- [ ] Ask the assistant to check one scouting line and confirm it calls `check_claim` and shows the stamp.

## 3. Detector task in Air (Junie writes a new hunch type)
Built: a CAN'T OBSERVE card whose reason is "in the data, no detector yet" has a "Write detector task" button
(`POST /api/task`). It writes `tasks/<claim-id>.md` with the claim, the field list, the steps, and the team's latest
12 rounds as references (series, map, round number) with an empty yes/no column to label. No round data goes in it.
`.junie/guidelines.md` holds the data rules first, then how to add a detector.
- [ ] Pick one real hunch from `eval/hunches.jsonl` labelled "in the data, no detector yet". A good first one is
      map pool (p51 "C9' map pool is much bigger and better."): it can be counted from `team_maps` alone.
- [ ] Paste it in the sheet, click "Write detector task", label the rounds in the task file by hand.
- [ ] Open the task in an Air session; Junie writes the detector, a test on synthetic fixtures (tests must pass with
      no data folder) and a check of the labelled rounds that runs only where the store exists; review the diff,
      merge it, commit `.air/`, `.junie/` and the task file from that session.
- [ ] Re-check the claim: it must return a stamp instead of CAN'T OBSERVE. Run `python -m proveit.eval --cold`, then
      `python -m proveit.proof`, and commit `eval/parse_cache.json` and `proof_results/`.

## 4. CI eval with a headless Junie agent
Built: `.github/workflows/eval.yml` runs the tests and `python -m proveit.eval --no-worse-than
proof_results/eval.json` on the committed parse cache with synthetic fixtures (no GRID data in CI). Any score below
the committed one fails the job, and the score goes to the job summary.
- [ ] Add a step that runs the eval through a custom headless Junie agent (needs the Junie token as a repository
      secret; the agent gets the repo only, never the data folder).
- [ ] After the repo exists: branch protection on `main` with the eval job as a required status check.
- [ ] For the video: a green run plus the required-check setting, or a real failure from the build.

## 5. Video (15-20 s JetBrains segment)
- [ ] The verdict's SQL opening in DataGrip and returning the card's count.
- [ ] The Air session where Junie writes the detector, and the re-checked card getting its stamp.
- [ ] The confusion matrix with its misses (`python -m proveit.eval` output or the eval page).
