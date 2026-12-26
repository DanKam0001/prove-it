# JetBrains: how the tools are wired into Prove It

The story of how the tools were used (and what Junie wrote) is in [AI_SHOWCASE.md](AI_SHOWCASE.md). This page is the
checklist: what is set up in the repo, what was checked in the tools, and the little that still needs a person at the
IDE. State on 27 Dec 2026.

## 0. Setup
- [x] All Products and AI Ultimate redeemed on the JetBrains Account (until 24 Feb 2027, no card). PyCharm, DataGrip,
      Air and the Junie CLI (26.12.2) installed.
- [x] The shared parts of `.idea/` are committed: the `.venv` interpreter, six run configurations (App, MCP server,
      Eval cold, Eval gate, Proof, Tests) and the DataGrip data source definition. `workspace.xml` stays out.
- [ ] Left: sign in with the JetBrains Account inside PyCharm and DataGrip (DataGrip still shows "Trial" in its
      status bar; the licence itself is redeemed).

## 1. DataGrip: every card's count, one click away
- [x] The card's "Open in DataGrip" button (`POST /api/datagrip`, `find_datagrip` in `proveit/app.py`) writes
      `queries/<claim-id>.sql` with the team filled in and opens it in DataGrip; without DataGrip the card shows the
      path instead. The file reads the right columns for round, map and pool cards.
- [x] A SQLite data source on `local_data/rounds.sqlite` in `.idea/dataSources.xml` (the database file is never
      committed).
- [x] Checked in the DataGrip window on 25 Dec 2026: the query file for "They go B after winning the pistol on attack"
      returns x = 12, n = 34 for G2 Esports, the card's own count ([screenshot](docs/datagrip.png)).
- [x] `fields_check.sql`, the hand check of the fields: series 2972913 gives one row per played round, a plant site on
      every planted round, and a buy and a winner on every round. Query 13 checks the pool table.

## 2. MCP server for Junie and AI Assistant
- [x] `python -m proveit.mcp_server` (stdio): `list_fields`, `check_claim`, `count_rounds`, `run_sql`. Every answer is
      a count, a rate or a stamp. `run_sql` reads only the team tables, returns counts per group and refuses to group
      by series, game or round. Tests: `tests/test_mcp.py`.
- [x] `.junie/mcp/mcp.json` registers it for Junie in this project. A Junie CLI session called `check_claim` on the
      demo line and got CONTRADICTED, 12 of 34.
- [ ] Left: add it in PyCharm, Settings > Tools > AI Assistant > Model Context Protocol: command
      `.venv\Scripts\python.exe`, arguments `-m proveit.mcp_server`, working directory this folder; then ask the
      assistant to check one scouting line.

## 3. Detector tasks for Junie
- [x] A CAN'T OBSERVE card whose reason is "in the data, no detector yet" has a "Write detector task" button
      (`POST /api/task`) that writes `tasks/<claim-id>.md`: the claim, the fields, the steps, no round data.
      `.junie/guidelines.md` puts the data rules first.
- [x] Map pool: Junie wrote the detector from [the task](tasks/c9-map-pool-is-much-bigger-and-better-e64ebc.md) in a
      data-free git worktree, 25 minutes, 23 files, 200 tests passing; reviewed and merged as is (4c90fe9). The claim
      went from CAN'T OBSERVE to a verdict (Cloud9 3 of 9 pool maps, league 41%: CAN'T TELL YET). There is no `.air/`
      folder because the Air window was not used; Junie ran as the headless CLI.
- [x] Second task written: [lose, the opening duel and an agent's first kill](tasks/parser-lose-opening-duel-and-agent-first-kill.md),
      found by pasting real notes into the live box. A worktree is ready for it; until it runs, those lines come back
      CHECK THE VOD (`tests/test_parse_guard.py`).
- [ ] Left: run that task through Junie (needs the Junie CLI token on this PC).

## 4. CI eval gate
- [x] `.github/workflows/eval.yml` runs the tests and `python -m proveit.eval --no-worse-than proof_results/eval.json`
      on every push and pull request, from the committed parse cache with synthetic fixtures (no GRID data in CI).
      A score below the committed one fails the job; the scores go to the job summary. The same gate is the
      "Eval (no worse than committed)" run configuration in PyCharm.
- [ ] Optional: a step that runs the eval through a headless Junie agent (the Junie token as a repository secret).
- [ ] Optional: branch protection on `main` with the eval job as a required check.

## 5. Video
- [x] Recorded: the Junie map pool session (screen capture, 25 Dec) and DataGrip returning the card's count.
- [ ] Left: the final cut with the narration.
