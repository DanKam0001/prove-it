# Detector task: map pool

Claim: "C9' map pool is much bigger and better." (team: Cloud9, eval hunch p51)

Stamp today: CAN'T OBSERVE (in the data, no detector yet: "map pool share").

Same family: p11 "However, Fnatic boast a very versatile map pool." (should also get a reading) and p37 "Haven has been
a staple of the G2 map pool throughout 2025" (stays CAN'T OBSERVE: it is about one map's place in a pool).

The data rules in `.junie/guidelines.md` come first. This worktree has no `local_data/` and no store on purpose:
everything here is built and tested on synthetic fixtures (`tests/synth.py`). Do not look for the store, the data
folder or any `.sqlite` file anywhere on this machine.

## What a map pool claim counts

A map pool cannot be read from one round, so it gets its own unit, `pool`, counted from `team_maps` alone:

- One **pool row** per team, league and map, for every map the team played at least `pool.min_games` times in that
  league (new TOML key in rules.md section 6: `[pool]` with `min_games = 2`). A map played once in a league is not
  part of the pool there.
- A pool row **matches** when the team has a winning record on that map in that league: it won more of those maps
  than it lost. A tie (for example 1-1) does not match.
- So the rate is "the share of the team's pool maps it wins more than it loses", and the claim is checked against
  the league base rate: the same count over every team's pool rows in the leagues the team's rows come from.

Word meanings (rules.md section 4), only when the line says "map pool":

| Words with "map pool" | Claim | Rate |
|---|---|---|
| big, bigger, biggest, deep, deeper, wide, wider, broad, versatile, strong, good, better, best, great | above | league base rate |
| small, smaller, shallow, narrow, thin, weak, bad, worse, worst, limited | below | league base rate |

Stays CAN'T OBSERVE (`in the data, no detector yet`, what = "map pool share"):
- the line names a map together with "map pool" or a pool word such as "staple" (p37);
- "map pool" with none of the words above (nothing is claimed about the pool);
- "map pool" with another team named in the line (a pool compared with a named team is not counted yet);
- "map pool" with a side, half, round, buy or opponent condition (a pool has none of those).

## What to change

1. **rules.md first**, before any code: section 3b gets a row ("a map pool | the team's pool rows (maps played at
   least `pool.min_games` times in one league, one row per league and map) | the team won more of those maps than it
   lost"); section 4 gets the two word rows above; section 5 item 8 says "a single map's place in a pool (map pool
   share)" instead of "map pool share"; section 6 gets `[pool] min_games = 2`. `proveit/rules.py` must read the new
   key (check how the other sections are read and how `rules_hash` is used).
2. **Store**: `proveit/store/derive.py` builds a `team_pool` table from `team_maps` with at least: `team`, `team_id`
   (of the latest game), `league`, `map`, `games`, `maps_won`, `maps_lost`, `winning` (1/0), and `played_on`,
   `series_id`, `game_id` of the latest game on that map in that league (so the engine's ordering and the recent
   window keep working). Index it like the other tables and add its count to `store_meta`.
3. **Engine** (`proveit/engine.py`): unit `pool` reads `FROM team_pool`; measure kind `map_pool` has hit `winning`.
   Filters that make no sense for a pool (side, half, round, buy, opponent, planted) are never applied to it. Each
   counted pool row becomes a tile; keep `STRIP_COLUMNS` behaviour (missing columns are skipped).
4. **Parser** (`proveit/parse/words.py`, `proveit/parse/grammar.py`, `proveit/vocab.py`): map the words above to
   a reading with `"unit": "pool"`, `"measure": {"kind": "map_pool"}` and claim op `above_league` or `below_league`
   (`proveit/vocab.py` OPS; match the existing reading shape exactly, see how "strong/weak" readings are built in
   `proveit/parse/words.py`). Keep the
   CAN'T OBSERVE cases above.
5. **Card text** (`proveit/describe.py` and wherever a unit name is shown): plain words, for example "maps in
   Cloud9's pool (played at least 2 times in a league) with a winning record: x of n". Tiles say map, league and
   the record (for example "Haven, VCT Americas, 3-1").
6. **MCP** (`proveit/mcp_server.py`): `check_claim` works through the engine; let `run_sql` read `team_pool` too, with
   the same counts-only rules (no grouping by series, game or round).
7. **fields_check.sql**: add a query that shows the `team_pool` rows of the two teams in series 2972913 (columns
   team, league, map, games, maps_won, maps_lost, winning) so a reader can check them by hand in DataGrip.
8. **Eval labels**: in `eval/hunches.jsonl`, p11 and p51 get the new reading as their hand reading. Keep the old
   hand reading in a `hand_before` field and add `"relabelled": {"on": "2026-12-25", "why": "map pool detector added
   (rules.md 3b); the old hand label said no detector yet"}`. Do not change any other hunch. `eval/validate_hunches.py`
   must accept the two new keys. `eval/label_by_count.py` must count unit `pool` on its own from `data["maps"]` in
   plain Python (do not import or copy the engine's SQL: it is the independent check).
9. **Tests** (synthetic only, `tests/synth.py` fixtures): a team with one map played 3 times and won 2 (matches), one
   map played twice and split 1-1 (no match), one map played once (not in the pool); the league base rate over two
   teams; the parser readings for p11's and p51's text, and p37's text staying CAN'T OBSERVE; the card text; the
   `run_sql` counts-only rule on `team_pool`; `label_by_count` pool counting on a tiny in-memory `data["maps"]`.

## Done when

1. `python -m pytest -q` passes (all old tests plus the new ones), run with
   `C:\Users\Fatal\Desktop\Hackathons\prove-it\.venv\Scripts\python.exe -m pytest -q` from this folder.
2. rules.md was changed before the code, and the code reads the new TOML key instead of a hard-coded 2.
3. Nothing outside this folder was read or written, and no data file was created or committed.
4. Leave the changes uncommitted. The coordinator reviews the diff, then runs `label_by_count`, `python -m
   proveit.eval --cold` and `python -m proveit.proof` where the store exists. (`python -m proveit.eval` cannot run
   here: its parse cache goes out of date when the parser changes, and the cold run needs the store.)

## Rounds to label

None for this detector: a pool row is a count of whole maps already in `team_maps`, so the check is the independent
counter in `eval/label_by_count.py` plus a hand read of the `fields_check.sql` pool query in DataGrip.
