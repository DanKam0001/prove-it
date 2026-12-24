# JetBrains: what the code already does, and what needs the tools

State on 25 Dec 2026: the licences are redeemed and the tools are installed; everything that could be done without
clicking inside an IDE is done and committed. What is left needs a person at the IDE (marked "Left").

## 0. Before anything
- [x] Register for the hackathon, redeem the All Products and AI Ultimate codes (on the JetBrains Account until
      24 Feb 2027, no card), and install PyCharm, DataGrip and Air (in `D:\Apps\JetBrains\`) and the Junie CLI.
- [x] The shared parts of `.idea/` are committed: the `.venv` interpreter, six run configurations (App, MCP server,
      Eval cold, Eval gate, Proof, Tests) and the data source definition. `workspace.xml` stays out (gitignored).
- [ ] Left: open the folder in PyCharm and DataGrip once and sign in with the JetBrains Account when asked.

## 1. Open in DataGrip
Built: the card's DataGrip button (`POST /api/datagrip`) writes `queries/<claim-id>.sql` with the team filled in, then
launches `datagrip64.exe` if it is on PATH or in the usual install folders (`proveit/app.py`, `find_datagrip`). If it
is not found, the card shows the file path instead. The file reads the right columns for round, map and pool cards.
DataGrip's `bin` folder is on the user PATH.
- [x] A SQLite data source on `local_data/rounds.sqlite` is defined in `.idea/dataSources.xml` (no password: SQLite
      has none; the file itself is never committed).
- [x] `fields_check.sql` checked on the store with the same SQL: series 2972913 gives one row per played round, with
      plant site on every planted round and buy and winner on every round. Query 13 checks the pool table.
- [x] The DataGrip query file for the CONTRADICTED demo card returns the card's 12 of 34; the map pool card's file
      returns its 3 of 9 (league 44 of 108).
- [ ] Left: the same in the DataGrip window (first time: click "Download missing driver files" if shown).
- [ ] Optional: add a map chip on a card, rerun, and check the new n against the edited SQL in DataGrip.

## 2. MCP server for Junie and AI Assistant
Built: `python -m proveit.mcp_server` (stdio). Tools: `list_fields`, `check_claim`, `count_rounds`, `run_sql`.
Every answer is a count, a rate or a stamp. `run_sql` reads only the team tables (`team_rounds`, `team_maps`,
`team_pool`), returns counts per group, and refuses to group by series, game or round. Tests: `tests/test_mcp.py`.
- [x] Junie: `.junie/mcp/mcp.json` registers the server; a Junie CLI session called `check_claim` on the demo line and
      got CONTRADICTED, 12 of 34.
- [ ] Left: add it in PyCharm, Settings > Tools > AI Assistant > Model Context Protocol: command
      `.venv\Scripts\python.exe`, arguments `-m proveit.mcp_server`, working directory this folder. Then ask the
      assistant to check one scouting line and confirm it calls `check_claim` and shows the stamp.

## 3. Detector task (Junie writes a new hunch type)
Built: a CAN'T OBSERVE card whose reason is "in the data, no detector yet" has a "Write detector task" button
(`POST /api/task`). It writes `tasks/<claim-id>.md` with the claim, the field list and the steps. No round data goes
in it. `.junie/guidelines.md` holds the data rules first, then how to add a detector.
- [x] Picked p51 "C9' map pool is much bigger and better." and wrote
      [the task](tasks/c9-map-pool-is-much-bigger-and-better-e64ebc.md) from the sheet. A pool is per league, not per
      round, so the hand check is the independent count in `eval/label_by_count.py` instead of 12 labelled rounds.
- [x] Junie did it: a headless Junie CLI session (not the Air window) in a git worktree with no data folder wrote the
      rules, the `team_pool` table, the engine and parser parts, the card text and tests on synthetic fixtures
      (200 passed in its run). Reviewed, merged as commit 4c90fe9. The session was screen-recorded for the video.
      There is no `.air/` folder because Air itself was not used.
- [x] Re-checked: the claim now gets TOO FEW ROUNDS (Cloud9 3 of 9 pool maps, league 41%) instead of CAN'T OBSERVE.
      `eval --cold` (98/104, no score lower), the proof (201 tests) and the labels are rerun and committed.

## 4. CI eval with a headless Junie agent
Built: `.github/workflows/eval.yml` runs the tests and `python -m proveit.eval --no-worse-than
proof_results/eval.json` on the committed parse cache with synthetic fixtures (no GRID data in CI). Any score below
the committed one fails the job, and the score goes to the job summary. The run for the map pool commit is green.
- [ ] Optional: a step that runs the eval through a headless Junie agent (needs the Junie token as a repository
      secret; the agent gets the repo only, never the data folder).
- [ ] Optional: branch protection on `main` with the eval job as a required status check.

## 5. Video
The script and shot list are in `SUBMIT\VIDEO_SCRIPT.md` (local only), and `SUBMIT\stage_video.ps1` opens every
screen. The Junie clips are `D:\prove-it_video\junie_map_pool_fast.mp4` (16 s) and `junie_map_pool_60s.mp4`.
- [ ] Left: record it (DataGrip returning the card's count, the Junie clip and the re-checked card, the eval page).
