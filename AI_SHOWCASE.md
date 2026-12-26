# AI workflow: how Prove It hands its own gaps to Junie

Prove It checks scouting notes against GRID pro VALORANT rounds. When a line asks about something the data holds but
no detector counts yet, the card says so, and the product itself writes the job for an agent. This page shows that
loop end to end with the JetBrains tools: the task the app writes, the Junie session that did it, the MCP server that
lets Junie call the product, DataGrip showing a card's count, and the CI gate that keeps any change from making the
scores worse. Every number here comes from the repo's own files and logs.

```
card: CAN'T OBSERVE (in the data, no detector yet)
  -> "Write detector task" button writes tasks/<claim-id>.md          (POST /api/task)
  -> Junie CLI does the task in a git worktree with no data folder     (.junie/guidelines.md: data rules first)
  -> diff reviewed and merged; cold eval and proof rerun on the real store
  -> CI gate: no eval score may drop                                   (.github/workflows/eval.yml)
  -> the same card now gives a verdict, and "Open in DataGrip" shows its count
```

## 1. The app writes the task

"C9's map pool is much bigger and better" is a real line from the eval set (p51). It used to come back CAN'T OBSERVE,
reason "in the data, no detector yet". On that card, "Write detector task" wrote
[tasks/c9-map-pool-is-much-bigger-and-better-e64ebc.md](tasks/c9-map-pool-is-much-bigger-and-better-e64ebc.md): the
claim, the fields that could count it, the steps (rules.md first, then store, engine, parser, card text, the
independent label count, tests), and what not to touch. No round data goes into a task file.

## 2. Junie did it: 25 minutes, 23 files, 200 tests

A headless Junie CLI session (Junie 26.12.2) ran the task in a separate git worktree that has no `local_data/` folder,
so the agent could not see the GRID data even by accident. From its run log, on 25 Dec 2026:

| Time | What Junie did |
|---|---|
| 01:26 | Read `.junie/guidelines.md`, the task file and `rules.md` |
| | Wrote the rules first: a pool is the maps a team played at least `pool.min_games` times in one league; a pool map counts when the team won more of those maps than it lost |
| | Built the `team_pool` table in derive, the pool unit in the engine and parser, card text and tiles, `run_sql` on the new table, a `fields_check.sql` query, and the independent pool count in `eval/label_by_count.py` |
| | Wrote four new test files on synthetic fixtures (store, parser, cards, labels): 58 passed |
| | Ran the whole suite: 1 failed, 199 passed. The eval page test compared against the committed parse cache, which the relabelled lines had changed; Junie rewrote that test to use synthetic cache data |
| | Whole suite again: **200 passed**. Ran `git diff --check`, listed the changed files, left everything uncommitted as the task asked |
| 01:51 | Session finished |

![Junie's session: one failing test, the fix, then 200 passed](docs/junie_session.png)

The diff: 23 files, 525 lines added and 43 removed, including `tests/test_pool_store.py`, `test_pool_parser.py`,
`test_pool_cards.py` and `test_pool_label.py`. It was reviewed and merged as is in commit `4c90fe9` ("Written by Junie
(headless CLI session in a data-free worktree)"). The only change made by hand afterwards was the DataGrip query file
for pool and map columns, with one more test (201).

On the real store, outside the worktree, the cold eval and the proof were rerun. The claim now gets a verdict:
Cloud9 have a winning record on 3 of their 9 pool maps (90% interval 14-60%) against a league rate of 41% (44 of
108), so it is CAN'T TELL YET, and nothing in the data backs "much better". The raw-feed labels still agree with the
store on all 104 hand readings, and no eval score went down.

## 3. Why it was safe to hand to an agent

- **The data never reaches the agent.** The GRID licence allows the data on this PC for the hackathon, not in a repo
  or anywhere else. Junie works in a worktree with no data folder and tests on synthetic fixtures (`tests/synth.py`);
  the store-backed checks run afterwards, outside it.
- **The rules come first.** `.junie/guidelines.md` opens with the data rules, then how to run things and how to add a
  detector. Every threshold lives in `rules.md`, so a new detector starts by writing its rule where a reviewer sees it.
- **Tests guard the licence.** `tests/test_licence.py` fails if a data file, extract or database is ever tracked.
- **The eval can only go up.** The CI job fails if any parser or stamp score drops below `proof_results/eval.json`.

## 4. Junie calls the product: the MCP server

`python -m proveit.mcp_server` exposes four tools: `list_fields`, `check_claim`, `count_rounds` and `run_sql`. Every
answer is a count, a rate or a stamp, never a round row; `run_sql` reads only the team tables and refuses to group by
series, game or round. `.junie/mcp/mcp.json` registers it for Junie in this project:

```json
{ "mcpServers": { "proveit": { "command": ".venv/Scripts/python.exe", "args": ["-m", "proveit.mcp_server"] } } }
```

Asked to check "they go B after winning the pistol on attack" for G2 Esports, a Junie session called `check_claim`
and answered CONTRADICTED, 12 of 34 rounds: the same card the app shows.

## 5. DataGrip: the card's count, one click away

Every card has "Open in DataGrip". It writes `queries/<claim-id>.sql` (the verdict query, the league base rate and
the counted rounds, with the team filled in) and opens it on the committed SQLite data source. In the DataGrip window
the demo card's file returns 12 and 34, the card's own x of n:

![DataGrip returning the card's 12 of 34](docs/datagrip.png)

## 6. PyCharm and the CI gate

The committed `.idea/` gives PyCharm the `.venv` interpreter and six run configurations: App, MCP server, Eval cold,
Eval gate ("no worse than committed"), Proof and Tests. The same gate runs on GitHub on every push and pull request
([.github/workflows/eval.yml](.github/workflows/eval.yml)): the tests on synthetic fixtures, then the eval from the
committed parse cache, with the scores written to the job summary.

## 7. The next task is already written

Pasting ordinary scouting notes into the live box on 27 Dec found four lines that came back as a confident card on
the wrong count. One ("their Operator gets the first kill on defense more than other teams") was fixed by hand. The
other three ("they lose most rounds on an eco", "they win most rounds when they get the first kill", "their Jett gets
the first kill") now say CHECK THE VOD (`tests/test_parse_guard.py`), and the real fix is written as the next Junie
task:
[tasks/parser-lose-opening-duel-and-agent-first-kill.md](tasks/parser-lose-opening-duel-and-agent-first-kill.md)
("lose" as a win claim with the complement rate, rounds after the opening duel, one agent's first kills).

## Honest limits

- Junie wrote one feature end to end, the map pool detector. The rest of Prove It was written outside Junie, and
  every Junie diff is reviewed by a person before it is merged.
- Air was not used: Junie ran as the headless CLI, so there is no `.air/` folder.
- The MCP server is registered for Junie; adding it to PyCharm's AI Assistant is still a step at the IDE.
- The second Junie task (section 7) has not been run yet.
- No GRID data was sent to Junie or any other model. The chat-model scouting report in the README's "second act" was
  written from a prompt alone and frozen; it is product content, not part of this workflow.

More detail: [JETBRAINS.md](JETBRAINS.md) (the setup checklist) and the README sections "From the IDE: the MCP server"
and "Built with JetBrains".
