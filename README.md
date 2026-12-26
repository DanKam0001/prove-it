# Prove It

Paste your scouting notes. Get back a checked game plan.

## Judge in 60 seconds

- **Try it:** [prove-it-brown.vercel.app](https://prove-it-brown.vercel.app). Paste a few lines of scouting notes
  (a first line like `# Cloud9` sets the team), press **Check my plan**, and click any card for the rounds behind it.
  Or press **Scout yourself: Cloud9** to see what a rival's notes on Cloud9 get right.
- **Video:** linked on the Devpost entry.
- **Does a call mean anything next match?** Calls frozen before each series and scored on the next one: PLAN FOR IT
  lines held 73% of the time, against 61% for the same lines on any team (28,024 checks, [below](#does-the-call-hold-next-series-the-forward-test)).
- **Does it read notes right?** On 91 hand-labelled lines it parses 83 and its stamps agree with an independent
  raw-feed count on 98 of 104 ([eval page](https://prove-it-brown.vercel.app/eval.html)).
- **How it was built with JetBrains AI:** [AI_SHOWCASE.md](AI_SHOWCASE.md): the app writes a task for a claim it
  cannot count yet, Junie builds the detector in a data-free worktree, the CI eval gate keeps every score from dropping.
- **Not claimed:** it does not predict who wins. It cannot see fakes, intent, comms or where an ability landed, and
  says CHECK THE VOD instead of guessing. It checks teams, sides, agents and roles, never a player. The live box runs
  on the builder's PC, which holds the licensed data; when that PC is off, the page shows the frozen example.

![Six lines of scouting notes on Cloud9, checked on the live box: two habits to plan for, two lines that are wrong, one too close to call, one to check on the VOD](docs/plan.png)

Every line of the notes is counted on real GRID pro VALORANT rounds, compared with the league, and comes back as a
call: **PLAN FOR IT**, **WRONG**, **CAN'T TELL YET** or **CHECK THE VOD**, each with a one-line action built from its
own numbers. Thin Game Changers samples get "can't tell yet", not a guess.

Every line becomes a claim and every claim gets a card. The card shows the rate, n,
the 90% Wilson interval, the league's base rate for the same thing, the SQL that counted it, and one tile per round
behind it. Prove It checks claims; it does not write them. When the data cannot see something, it says so instead
of guessing.

Every number in this file comes from [proof_results/SUMMARY.md](proof_results/SUMMARY.md), which
`python -m proveit.proof` writes by running the product on the round store.

## The example doc

The sheet opens with a scouting doc about G2 Esports. Checked through the app's own `/api/check` route
([demo.json](proof_results/demo.json)):

| Line | Call | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---|---:|---:|---:|---:|
| They are strong on defense. | PLAN FOR IT | SUPPORTED | 442 of 760 rounds | 0.582 | 0.552-0.611 | 0.491 (3327 of 6775) |
| They are strong on Ascent. | PLAN FOR IT | SUPPORTED | 11 of 12 maps | 0.917 | 0.699-0.981 | 0.500 (26 of 52) |
| They go B after winning the pistol on attack. | WRONG | CONTRADICTED | 12 of 34 rounds | 0.353 | 0.234-0.494 | 0.390 (113 of 290) |
| They win most pistol rounds against Cloud9. | CAN'T TELL YET | TOO FEW ROUNDS | 10 of 14 rounds | 0.714 | 0.494-0.865 | 0.467 (42 of 90) |
| They love to fake A before hitting B. | CHECK THE VOD | CAN'T OBSERVE | | | | not in the data |
| Their Sova recons early on attack. | PLAN FOR IT | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |

10 of 14 looks like "most", but the interval still reaches below half, so the card refuses to call it. A fake is a
plan, and GRID records what happened, not what a team meant. The Sova line clears the league's 75% (its whole
interval sits above it), and its card shows where: on Ascent, where Sova stood for the 56 early recon casts in the 72
rounds counted there, binned on the map.

## Does the call hold next series? The forward test

A check on past rounds is only worth having if it says something about the next match. The forward test
([proveit/forward.py](proveit/forward.py), run by `python -m proveit.proof`, [forward.json](proof_results/forward.json))
replays the season: for 19 fixed scouting lines and every one of 159 teams, it freezes the call on the rounds played
before each series (the team's and the league's), then counts the same line on that series alone. 28,024 checks.

| Call, frozen before the series | Lines | Held next series | The same lines on any team |
|---|---:|---:|---:|
| PLAN FOR IT | 2048 | 1501 (73.3%) | 61% |
| WRONG | 10415 | 1409 (13.5%) | 15% |
| EVERY TEAM DOES IT | 2883 | 2599 (90.1%) | 90% |
| CAN'T TELL YET | 12666 | 6180 (48.8%) | 49% |

- **PLAN FOR IT is the call that carries information.** Those lines held on the next series 73% of the time, 12
  points above the same lines on any team. The biggest gains: first kill on attack 60% vs 41%, strong on defense 68%
  vs 52%, strong on attack 64% vs 50%, first kill on defense 78% vs 65%, pistol rounds 77% vs 66%.
- **WRONG says "drop this line", not "this team is unusual".** It mostly catches lines that are wrong for nearly every
  team (an Operator on most defense rounds, fast plants); they held 14% next series, about what those lines do
  anyway (15%).
- **CAN'T TELL YET is a coin flip next series** (49%), which is why the card refuses to call it.
- All 28,024 raw lines held 42% of the time, pulled down by lines almost no team does, so the matched column is the
  fair comparison.
- Real pundit lines from the eval set, frozen the day after they were published: 33 could be scored, 24 of them were
  CAN'T TELL YET on the day, and only 7 got a firm call (3 held as called). Too few to score.

Held means the next series' rate is on the line's own side: at least the word's rate for usually and always, at most
it for rarely and never, above (below) the frozen league rate for strong (weak). Lines that quote an exact percentage
or a map pool are left out. The page header quotes the PLAN FOR IT line.

## Scout yourself: what a rival's notes on you get right

Turn it around. Press **Scout yourself: Cloud9** (or open the page with `#self`) and it checks eight lines a rival
might write about Cloud9. Tick **Notes about my own team** on any paste to get the same view: the calls and numbers
stay the same, and each action says what the rival can read about you
([proof_results/self_scout.json](proof_results/self_scout.json)):

| A rival's line on Cloud9 | Call | Rounds | What it means for Cloud9 |
|---|---|---:|---|
| Their Breach uses Fault Line early on attack. | PLAN FOR IT | 98 of 130 | A real tell (75% against the league's 64%): break it or bait it |
| Their Sova recons early on defense. | PLAN FOR IT | 125 of 183 | Also a tell (68% against 61%) |
| They go B on attack. | WRONG | 129 of 364 | B on 35% of plants: a rival who stacks B is wrong |
| They always have an Operator on defense. | WRONG | 96 of 486 | 20% of rounds, nowhere near "always" |
| They save after losing the pistol. | EVERY TEAM DOES IT | 32 of 42 | True, but the league saves more (87%): no read |
| They are strong on attack. | CAN'T TELL YET | 250 of 475 | 53% against the league's 51%: too close to read |
| They win the pistol on defense. | CAN'T TELL YET | 26 of 45 | Too few rounds to tell |
| They fake A then hit B on Lotus. | CHECK THE VOD | | GRID does not record fakes |

So of eight plausible notes, two are habits a rival can really use, and the rest are wrong, true of every team, or
not yet readable. The wording is a second template per call in `proveit/describe.py` (`prepare(..., you=True)`),
with no model involved.

![The Breach card opened: 98 of 130 rounds, the binned chart of where the casts came from on Lotus, and the round strip](docs/card.png)

## The stamps

The rules are fixed in [rules.md](rules.md) before any claim is checked, and `proveit/rules.py` is the only place the
code reads a threshold from. The values in force ([rules.json](proof_results/rules.json)):

- A claim's words set the rate it asserts: always 0.85, almost always 0.75, usually 0.5, often 0.35, sometimes 0.2,
  rarely 0.2, never 0.1. "Strong" and "weak" compare the team with its league's base rate.
- Below the sample floor of 8, the card says **TOO FEW ROUNDS** and shows no verdict.
- **SUPPORTED** when the whole 90% interval clears the claimed rate; **CONTRADICTED** when the whole interval misses
  it; otherwise **TOO FEW ROUNDS**, because the rounds cannot tell yet.
- **TRUE BUT NOT A TELL**: supported, but the league's base rate sits inside the team's interval, so every team does
  it about as often and it tells a coach nothing about this opponent.
- **STALE**: the team's last 90 days say the opposite of its whole record.
- **CAN'T OBSERVE**, with a reason: "not in the data" (fakes, intent, comms, map bans, where an ability landed),
  "in the data, no detector yet" (lurks, setups, one map's place in a pool), or "about a player" (Prove It checks teams, sides, agents
  and roles only).
- A line in words the grammar does not read yet ("they lose most rounds on an eco", "their Jett gets the first
  kill") comes back CAN'T OBSERVE with what is not read, never a confident card on a different count
  ([tests/test_parse_guard.py](tests/test_parse_guard.py)).
- A stopped store or bad SQL gives a **DATA ERROR** card with the message, never a blank page.

Each stamp maps to a coach's call: SUPPORTED is **PLAN FOR IT**, CONTRADICTED is **WRONG**, TRUE BUT NOT A TELL is
**EVERY TEAM DOES IT**, STALE is **CHANGED LATELY**, TOO FEW ROUNDS is **CAN'T TELL YET** and CAN'T OBSERVE is
**CHECK THE VOD**. The sheet lists the calls in that order, as a game plan, and "Copy plan" puts it on the clipboard.
Every card's action is built from its own numbers, no model involved: "Plan for it: won in 442 of 760 rounds (58%),
against the league's 49% (3327 of 6775)", "Don't plan for it: planted B in 12 of 34 rounds (35%), not "usually" (at
least 50%)", "Can't tell yet", or "Check the VOD".

What it can count: wins by side, map and half; map wins; pistol, post-pistol (anti-eco) and bonus rounds after a
pistol win or loss; rounds after a round win, a round loss or the team's own eco; plant site and plant timing; first
kills and first deaths; opening kills with a weapon; the Operator and other weapons at the end of the buy phase, for
the team or one of its agents; buy type for the team and its opponent, and thrifties; agents and role counts; ability
casts by kind (smoke, flash, molly, wall, trap, drone, dog, stun, heal, recon, teleport, dash) or by name, for the
team or one agent, in the buy phase, early, in the first N seconds or after the plant. [FIELDS.md](FIELDS.md) lists
every field and where it comes from in the feed.

## Ability-cast and economy claims

The proof run sends a second doc through `/api/check` ([upgrades.json](proof_results/upgrades.json)):

| Line | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---:|---:|---:|---:|
| Their Sova recons early on attack. | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |
| They smoke in the buy phase on defense. | CONTRADICTED | 242 of 760 rounds | 0.318 | 0.291-0.347 | 0.323 (2189 of 6775) |
| Their Viper mollies after the plant. | CONTRADICTED | 17 of 241 rounds | 0.071 | 0.048-0.103 | 0.112 (247 of 2196) |
| They force after losing a round. | CONTRADICTED | 205 of 596 rounds | 0.344 | 0.313-0.377 | 0.337 (2031 of 6021) |
| They get a lot of thrifties. | TOO FEW ROUNDS | 23 of 81 rounds | 0.284 | 0.210-0.372 | 0.199 (142 of 713) |

The casts come from the hackathon's ability supplement: 1388106 casts in the store, and every counted map has them
([data_scale.json](proof_results/data_scale.json) `ability_casts`). It records where the caster stood, not where the
ability landed, so "they smoke B main" is CAN'T OBSERVE. No eval line uses these words yet, so the eval scores below
do not cover them.

## Where it happened: the minimap

An open card shows, above its round strip, where the counted rounds happened, one schematic per map: where the spike
went down for plant and round claims, where the team's player stood in the round's first duel for first-kill and
opening-weapon claims, and where the caster stood for cast claims (not where the ability landed). Rounds where the
claim held are drawn in orange, on top.

The schematic is drawn from the store's own coordinates, never a map image, logo or artwork. `proveit/minimap.py`
bins every kill (killer and victim) and every buy-phase cast on a map into a 60-cell grid; a cell with at least three
is floor. Sites sit at their centres from `proveit/sites.py`, and the map is turned so the attackers' spawn (the
middle of their buy-phase casts) is at the bottom, which is not the in-game orientation. Walls, doors and heights are
not in the data. Derive stores the outlines: 13 maps, each from 1429 to 182539 positions
([data_scale.json](proof_results/data_scale.json) `map_frames`). For the demo card "They go B after winning the
pistol on attack" all 34 counted rounds are placed, and every point falls on the drawn floor; the counts for every
proof card are in [RESULTS.md](RESULTS.md).

The hosted copy and the live paste box never carry a position. For utility and Operator claims (ability casts, first
kills and deaths, opening kills with a weapon) they show a binned chart instead (`proveit/charts.py`): the map with the
most counted rounds, the floor and the rounds where the claim held both binned into 24 cells across, each cell shaded
by how many of those rounds fell in it, plus site letters and the attack spawn on the same cells. It is drawn on the
PC that holds the store and leaves it as shaded squares, a chart in the licence's sense, from which no round's
position can be read back. The proof run records each chart's map and counts ([demo.json](proof_results/demo.json)
`chart`), and the hosted build refuses to upload a chart whose counts differ. For the Sova card: Ascent, 56 casts
that made the claim hold, in the 72 rounds counted there.

## Second act: a chat model's scouting report, line by line

Coaches now get scouting docs from chat models too. [eval/second_act/prompt.txt](eval/second_act/prompt.txt) asks
a model for ten confident tendencies of Cloud9 in VCT Americas 2025, about the team only, never a player. The model
gets that prompt and nothing else: no field list, no round, no count. Its reply is frozen once in
`eval/second_act/report.json` with the model's name, the day, and the prompt's hash, and is never remade.
`python -m proveit.second_act` pastes it into `/api/check` as written and keeps every card in
`proof_results/second_act.json`; in the local app a "Load the LLM report" button does the same on the sheet. The report
was frozen once (claude-sonnet-5-5, 8 Dec 2026; [eval/second_act/README.md](eval/second_act/README.md)). Its ten lines
read as 17 claims: 16 come back CAN'T OBSERVE and 1 TRUE BUT NOT A TELL
([SUMMARY.md](proof_results/SUMMARY.md#the-llm-scouting-report-stamped-line-by-line-second_actjson)). A confident
report the rounds cannot check is the point of the second act.

## The data

The round store is built from the GRID VALORANT feeds in the hackathon's starter repo
([data_scale.json](proof_results/data_scale.json)):

- 857 VALORANT series listed, 856 ingested; 1969 maps and 40278 rounds counted; 297506 kills; 54994 plants.
- Dates (UTC): 2025-01-16T22:00:00Z to 2026-09-02T23:30:00Z.
- 12 leagues: VCT Americas 2025, Masters 2025 and Game Changers by region. League base rates are per league.
- Left out: 98 of 2081 games GRID marked invalid, and 14 maps whose round winners do not add up to a score a map can
  end on. 12 maps whose round numbers skip were renumbered in play order. Rolled-back rounds are dropped.
- All five store integrity checks return 0 rows ([integrity.json](proof_results/integrity.json)).

The Game Changers leagues are much thinner than VCT: GC Oceania has 300 rounds, VCT Americas 2025 has 5540. The
sample floor and the interval are what keep a thin league from producing a confident verdict.

## How well it reads notes: parsing accuracy on a development set

This section measures reading, not prediction (the forward test above measures that). `python -m proveit.eval`
scores the parser and the stamps against hand labels on 91 lines: 67 real public lines
(match previews, articles, forum posts, each with its quote, URL and capture date in
[eval/hunches.jsonl](eval/hunches.jsonl)) and 24 constructed ones, scored separately
([eval.json](proof_results/eval.json)). The labels come from a separate counting script
([eval/label_by_count.py](eval/label_by_count.py)) that reads the raw feeds, not the engine.

| | Lines parsed right | Stamps agree | Always-SUPPORTED baseline |
|---|---:|---:|---:|
| Public | 59/67 | 74/80 | 10/80 |
| Constructed | 24/24 | 24/24 | 1/24 |
| All | 83/91 | 98/104 | 11/104 |

The grammar was written with these lines in view, so this is a development set, not a held-out test. The 8 lines
it gets wrong are listed with what went wrong in [RESULTS.md](RESULTS.md). The app's eval page (`/eval.html`, linked
from the sheet) shows the same run: the confusion matrix beside the always-SUPPORTED baseline's, both scores, every
miss with the hand reading and the parsed one, and the git dates of the lines, the labels and the parser. It reads
`/api/eval`, which returns what `python -m proveit.eval` prints, from the committed parse cache.

![The eval page: confusion matrix beside the always-SUPPORTED baseline, both scores and every miss](docs/eval.png)

## Run it on your own machine

You need Python 3.12 (the proof run used 3.12.10, [timings.json](proof_results/timings.json)) and your own clone of
the GRID data repo
(`cloud9esports/stl-hackathon-2026-grid-starter`). Prove It never ships or downloads the data.

```bash
# 1. the data: put the clone next to this folder, or point STL_DATA_DIR at it
git clone https://github.com/cloud9esports/stl-hackathon-2026-grid-starter ../stl-hackathon-2026-grid-starter

# 2. the environment
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt      # macOS/Linux: .venv/bin/python

# 3. the round store (local_data/rounds.sqlite, gitignored). Ingest is resumable and runs in chunks:
#    rerun it until it prints "ingesting 0 series". At most 2 worker processes.
.venv\Scripts\python.exe -m proveit.store.ingest --limit 100
.venv\Scripts\python.exe -m proveit.store.casts      # the ability supplement, placed on the store's rounds
.venv\Scripts\python.exe -m proveit.store.derive

# 4. the verdict sheet: open http://127.0.0.1:8000
.venv\Scripts\python.exe -m proveit.app --port 8000
```

Then:

```bash
.venv\Scripts\python.exe -m pytest -q             # synthetic fixtures; passes with no data folder
.venv\Scripts\python.exe -m proveit.eval          # scores from the committed parse cache
.venv\Scripts\python.exe -m proveit.eval --cold   # re-parse and re-check every line on your store
.venv\Scripts\python.exe -m proveit.proof         # rebuild everything in proof_results/
```

On the sheet: paste lines (a `# Team` heading sets the team for lines that say "they"), press Check, click a card to
open its minimap and round strip. Each card's chips and SQL can be edited and rerun. "Open in DataGrip" writes the
card's SQL to `queries/<claim-id>.sql` and opens it in DataGrip when it is installed. A CAN'T OBSERVE card whose
reason is "in the data, no detector yet" can write `tasks/<claim-id>.md`: the claim, the fields, and the team's latest
rounds by reference, to label and hand to whoever writes the detector.

## The hosted copy, with a live paste box

```bash
.venv\Scripts\python.exe -m proveit.static        # writes site/ (gitignored): index.html and static/
```

It sends the example doc through `/api/check` on your store and keeps what the six cards show: the stamps, counts,
intervals, league rates, readings and SQL, for each counted round only its strip tile (map, round number, site, buy,
won or lost), and the Sova card's binned map chart. No series ids, opponents, dates, positions, round table or
database, so no schematic with points and no second act. It refuses to build unless every card equals [proof_results/demo.json](proof_results/demo.json). The page
cannot run a query of its own. Its eval page shows [proof_results/eval.json](proof_results/eval.json) as it is.

The paste box is live: [prove-it-brown.vercel.app](https://prove-it-brown.vercel.app) sends pasted notes to
`python -m proveit.public`, a second small app on the PC that holds the store, through a tunnel. The GRID licence
lets results and charts be shown to judges and in demos but not the data or anything that rebuilds it, so the rows
never leave that PC. The live app has three routes (`/api/health`, `/api/check`, `/api/second-act`), takes no SQL,
returns the same card keys as the hosted copy with the strip cut to the latest 40 counted rounds and binned map charts
for up to 4 utility or Operator claims, caps a paste at 40
lines, and limits each address to 10 checks a minute and 120 a day (600 a day overall). The pasted text is not kept.
When the PC is off, the page says so and shows the frozen example instead.

```bash
.venv\Scripts\python.exe -m proveit.public --port 8766                 # the live checker, on 127.0.0.1
.venv\Scripts\python.exe -m proveit.deploy --prod --live https://HOST  # point the hosted page at its tunnel
```

```bash
.venv\Scripts\python.exe -m proveit.deploy             # check site/ and stage it; uploads nothing
.venv\Scripts\python.exe -m proveit.deploy --preview   # Vercel preview, behind Vercel login
.venv\Scripts\python.exe -m proveit.deploy --prod      # the public copy
```

The upload refuses unless `site/` holds exactly the seven files the builder writes, the cards still equal the proof
run, and no file carries a series, game or round id, a match date, a position, a local path, an email address or
anything shaped like a key. The page is served with `X-Robots-Tag: noindex`.

## From the IDE: the MCP server

```bash
.venv\Scripts\python.exe -m proveit.mcp_server   # stdio
```

Tools: `list_fields`, `check_claim`, `count_rounds`, `run_sql`. Add it to Junie or AI Assistant as an MCP server with
that command and this folder as the working directory. Every answer is a count, a rate or a stamp, never a round row:
`run_sql` reads only the team tables (`team_rounds`, `team_maps`, `team_pool`), returns counts per group and refuses to group by series, game or round.

`.junie/mcp/mcp.json` registers it for Junie in this project, so a Junie session (IDE or CLI, with the project
trusted) can call `check_claim`: asked to check "they go B after winning the pistol on attack" for G2, it answers
CONTRADICTED, 12 of 34. `.junie/guidelines.md` puts the data rules first.

## Built with JetBrains: the map pool detector Junie wrote

The `.idea/` folder holds the shared PyCharm setup (the `.venv` interpreter; run configurations for the app, the MCP
server, the cold eval, the CI gate, the proof and the tests) and the DataGrip data source on `local_data/rounds.sqlite`
(the file itself is never committed). `fields_check.sql` is the hand check of the fields in DataGrip.

"C9's map pool is much bigger and better" used to come back CAN'T OBSERVE (in the data, no detector yet). The sheet's
"Write detector task" button wrote [the task](tasks/c9-map-pool-is-much-bigger-and-better-e64ebc.md), and Junie (a
headless Junie CLI session in a git worktree with no data folder) did it as written: rules.md first (a pool is the
maps a team played at least `pool.min_games` times in one league, and a pool map counts when the team won more of
those maps than it lost), then the `team_pool` table, the engine and parser, the card text, `run_sql`, the
independent count in `eval/label_by_count.py`, and tests on synthetic fixtures (200 passed in its run). The diff was reviewed and
merged as is; only the DataGrip query file was adjusted afterwards for pool and map columns (one more test, 201).

![Junie's session: one failing test, Junie's fix, then 200 passed](docs/junie_session.png)

On the round store the claim now gets a verdict: Cloud9 have a winning record on 3 of their 9 pool maps (90% interval
14-60%) against a league rate of 41% (44 of 108), so it is CAN'T TELL YET either way, and nothing in the data
backs "much better". The raw-feed labels agree with the store on all 104 hand readings, and "Haven has been a staple
of the G2 map pool" stays CAN'T OBSERVE: it is about one map's place in a pool.

Every card's "Open in DataGrip" writes its SQL with the team filled in; in the DataGrip window the demo card's file
returns the card's own 12 of 34:

![DataGrip returning the demo card's 12 of 34](docs/datagrip.png)

The whole workflow, step by step with its limits, is in [AI_SHOWCASE.md](AI_SHOWCASE.md); the setup checklist is
[JETBRAINS.md](JETBRAINS.md).

## Continuous eval

[.github/workflows/eval.yml](.github/workflows/eval.yml) runs the tests and the eval on every push and pull request,
from the committed parse cache with synthetic fixtures (no GRID data in CI). `--no-worse-than
proof_results/eval.json` fails the job if any score drops below the committed one.

## What is in this repo, and what is not

The GRID data is licensed for the hackathon. This repo holds code, rules, the public eval lines and their labels, and
aggregates. It never holds a data file, an extract, a round table or a database built from the data: the round store
lives in `local_data/`, which is gitignored, and `tests/test_licence.py` fails if any such file is tracked.
`proof_results/` holds counts, rates and round references (series id, map, round number) only. No round data is sent
to any model or outside service, and claims stay about teams, sides, agents and roles.

## Layout

- `proveit/store/`: ingest from the feeds, then derive one row per team per round (`team_rounds`) and per map.
- `proveit/parse/`: the deterministic claim grammar. The same paste always gives the same chips.
- `proveit/engine.py`, `proveit/stamps.py`: the SQL, the Wilson interval, the base rate and the stamp.
  `proveit/minimap.py`: the map outlines and where a card's rounds happened.
  `proveit/charts.py`: the binned map chart the hosted copy and the live paste box show instead of positions.
- `proveit/app.py`, `proveit/web/`: the verdict sheet. `proveit/static.py`: its hosted copy. `proveit/public.py`:
  the live paste box behind it.
  `proveit/mcp_server.py`: the MCP tools.
- `proveit/eval.py`, `eval/`, `proveit/web/eval.*`: the frozen lines, the hand labels, the scorer and its page.
  `proveit/proof.py`: the proof run. `proveit/second_act.py`, `eval/second_act/`: the frozen model report.

Data: GRID esports data, from the Sky's The Limit hackathon starter repo. Licence for the code: [MIT](LICENSE).
