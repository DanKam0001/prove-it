# Results

Every number here is copied from a file in [proof_results/](proof_results/), written by `python -m proveit.proof`
(run of 2026-12-26T19:22:05+00:00 UTC, [SUMMARY.md](proof_results/SUMMARY.md)). That command runs the real product
on the round store built from the GRID feeds: it starts the app, sends the example doc, a second doc of
ability-cast and economy claims and a rival's notes on Cloud9 through `/api/check`, replays the season for the
forward test, stamps the frozen chat-model report, scores the eval, runs the tests and checks the store. What
failed or is not done yet is listed at the end.

## 1. The example doc

[demo.json](proof_results/demo.json) holds each card as the app returned it, with every counted round by reference
(series id, map, round number, whether it matched).

| Line | Call | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---|---:|---:|---:|---:|
| They are strong on defense. | PLAN FOR IT | SUPPORTED | 442 of 760 rounds | 0.582 | 0.552-0.611 | 0.491 (3327 of 6775) |
| They are strong on Ascent. | PLAN FOR IT | SUPPORTED | 11 of 12 maps | 0.917 | 0.699-0.981 | 0.500 (26 of 52) |
| They go B after winning the pistol on attack. | WRONG | CONTRADICTED | 12 of 34 rounds | 0.353 | 0.234-0.494 | 0.390 (113 of 290) |
| They win most pistol rounds against Cloud9. | CAN'T TELL YET | TOO FEW ROUNDS | 10 of 14 rounds | 0.714 | 0.494-0.865 | 0.467 (42 of 90) |
| They love to fake A before hitting B. | CHECK THE VOD | CAN'T OBSERVE | | | | not in the data |
| Their Sova recons early on attack. | PLAN FOR IT | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |

The Sova card also carries a binned map chart (`chart` in demo.json): Ascent, 56 casts that made the claim hold in
the 72 rounds counted there. An empty paste gets 0 cards and the message "Nothing to check: paste one or more scouting lines.".

## 1b. The forward test: did the calls hold next series?

[forward.json](proof_results/forward.json), made inside `python -m proveit.proof` by
[proveit/forward.py](proveit/forward.py). For 19 fixed lines and every one of 159 teams, the call is frozen on the
rounds played before each series (the team's and the league's, the recent window too), then the same line is counted
on that series alone: 28,024 checks. A fast path computes the frozen calls; a test compares it with
`engine.check(..., before=day)` on every sheet line, three teams and every series day (all identical), and 110 random
comparisons on the real store gave 0 mismatches.

| Call, frozen before the series | Lines | Held next series | The same lines on any team |
|---|---:|---:|---:|
| PLAN FOR IT | 2048 | 1501/2048 (73.3%) | 61% |
| WRONG | 10415 | 1409/10415 (13.5%) | 15% |
| CHANGED LATELY | 12 | 7/12 (58.3%) | 63% |
| EVERY TEAM DOES IT | 2883 | 2599/2883 (90.1%) | 90% |
| CAN'T TELL YET | 12666 | 6180/12666 (48.8%) | 49% |

PLAN FOR IT lines said 72% on average when frozen and the next series gave 65% (1145 lines with a rate): a small
shrink toward the league, as expected. WRONG adds little beyond the line itself (13.5% vs 15%): it flags lines that
are wrong for nearly every team. The per-line table is in [SUMMARY.md](proof_results/SUMMARY.md). Published pundit
lines from the eval set: 33 scorable, 24 CAN'T TELL YET on the day, 7 firm calls of which 3 held as called; too few
to score.

## 1c. Scout yourself: a rival's notes on Cloud9

[self_scout.json](proof_results/self_scout.json): eight lines a rival might write about Cloud9, through the same
`/api/check` with each action worded for the team the notes are about. Calls: PLAN FOR IT 2, WRONG 2, EVERY TEAM
DOES IT 1, CAN'T TELL YET 2, CHECK THE VOD 1. The two real tells: their Breach uses Fault Line in the first 20 s in
98 of 130 attack rounds (75%, league 64%), and their Sova recons early in 125 of 183 defense rounds (68%, league
61%). "They go B on attack" is WRONG (B on 129 of 364 plants, 35%), and "they save after losing the pistol" is true
(32 of 42) but the league saves more (87%), so it gives nothing away. The full table is in
[SUMMARY.md](proof_results/SUMMARY.md).

## 1d. Lines it cannot read yet

Pasting ordinary notes into the live box on 27 Dec found four lines that came back as a confident card on a
different count: "they lose most rounds on an eco" (counted as being on an eco), "they win most rounds when they get
the first kill" and "their Jett gets the first kill" (both counted as the team's first kills), and "their Operator
gets the first kill on defense more than other teams" (weapon and comparison dropped). The first three now come back
CHECK THE VOD with what is not read yet; the Operator line is read as an opening kill with the Operator compared with
the league (16 of 271 rounds, 6%, against the league's 9%: WRONG). `tests/test_parse_guard.py` holds these lines.
Reading them properly ("lose" as a win claim with the complement rate, rounds after the opening duel, one agent's
first kills) is written up as a task in [tasks/](tasks/parser-lose-opening-duel-and-agent-first-kill.md). The eval
scores did not change.

## 1e. Second act: a chat model's scouting report

[second_act.json](proof_results/second_act.json): ten confident tendencies of Cloud9 written by claude-sonnet-5-5 on
8 Dec 2026 from [eval/second_act/prompt.txt](eval/second_act/prompt.txt) alone (no field list, no rounds), frozen
once and pasted as written. Its ten lines read as 17 claims: 16 CAN'T OBSERVE (fast executes, rotations, stacks,
"disciplined economy" said as plans) and 1 TRUE BUT NOT A TELL (a controller, an initiator and a sentinel in 783 of
961 rounds, 81%, against the league's 82%).

## 2. Parser and stamps against the hand labels (parsing accuracy on a development set)

The eval set is 91 lines: 67 real public lines, each with its verbatim quote, source URL and capture date, and 24
constructed lines, marked `source: "constructed"` and scored separately ([eval.json](proof_results/eval.json)). The
hand labels (104 readings) come from [eval/label_by_count.py](eval/label_by_count.py), a plain counting script over
the raw feeds that shares no code with the engine. Git dates: `eval/hunches.jsonl` first committed
2026-12-07T22:54:08+11:00, `eval/labels.json` 2026-12-07T23:25:45+11:00, the parser folder 2026-12-07T23:49:25+11:00.

**The grammar was written with these lines in view: this is a development set, not a held-out test.**

| | Lines parsed right | Readings matched | Stamps agree | Always-SUPPORTED baseline |
|---|---:|---:|---:|---:|
| Public | 59/67 (88.1%) | 73 of 80 | 74/80 (92.5%) | 10/80 (12.5%) |
| Constructed | 24/24 (100.0%) | 24 of 24 | 24/24 (100.0%) | 1/24 (4.2%) |
| All | 83/91 (91.2%) | 97 of 104 | 98/104 (94.2%) | 11/104 (10.6%) |

Confusion matrix, all lines (rows: hand label; columns: the stamp Prove It gave):

| Label \ Stamp | SUPPORTED | CONTRADICTED | TOO FEW ROUNDS | TRUE BUT NOT A TELL | CAN'T OBSERVE | no reading |
|---|---:|---:|---:|---:|---:|---:|
| SUPPORTED | 11 | | | | | |
| CONTRADICTED | | 23 | | 1 | | |
| TOO FEW ROUNDS | 1 | | 32 | | 3 | 1 |
| TRUE BUT NOT A TELL | | | | 3 | | |
| CAN'T OBSERVE | | | | | 29 | |

The cold run (parse and check all 91 lines on the store) took 2.946 s. With the committed parse cache the eval
takes 0.01 s and needs no data, which is how CI runs it.

## 3. What it gets wrong

The parser misreads 8 lines (p15, p23, p25, p36, p43, p45, p50, p58). Two of them still get the right stamp; six
stamps disagree with the label:

| Line | Text | What the parser did | Label -> stamp |
|---|---|---|---|
| p15 | "G2 further extended their lead with the second pistol win of the series" | read "second pistol" as the second-half pistol only | TOO FEW ROUNDS -> **SUPPORTED** |
| p45 | "The defense was so suffocating that LEVIATÁN was only able to plant a handful of times" | missed "only ... a handful": read "plants usually" instead of "rarely" | CONTRADICTED -> **TRUE BUT NOT A TELL** |
| p25 | "FNATIC's defense put on a show, with their young gun kaajak really coming alive." | did not read "put on a show" as strong | TOO FEW ROUNDS -> CAN'T OBSERVE |
| p36 | "Sentinels found an edge over C9 on defense" | did not read "found an edge" as strong | TOO FEW ROUNDS -> CAN'T OBSERVE |
| p50 | "C9 bind looked kinda insane. They had a different setup every round and really outplayed everyone" | kept the setups refusal, missed the map-win claim | TOO FEW ROUNDS -> CAN'T OBSERVE |
| p43 | "G2 banned their opponent's best map, Bind" | kept the ban refusal, missed the claim about the opponent's Bind | TOO FEW ROUNDS -> no reading |
| p23 | "Apart from a few eco rounds they managed to win, G2 weren't able to put much together on their attack." | read "not usually" instead of "below the league" | stamp agrees |
| p58 | "Shopify went all-in on an eco, investing three ultimates" | added an eco-buy claim next to the ultimates refusal | stamp agrees |

The two in bold are the errors that matter: the card gives a verdict the rounds do not back. p15 is the one wrong
SUPPORTED in the set. The other four fail safe: the card refuses instead of guessing.

## 4. The store against the raw feeds

For all 104 hand readings, the engine's count on the store and the counting script's count on the raw feeds are
identical: 104 of 104 (stamp, x and n). This cross-check found one real bug during the build: on maps whose round
numbers were closed up, the store looked players up by the renumbered round. It was fixed before this run.

The five store integrity checks all return 0 rows ([integrity.json](proof_results/integrity.json)): every round has
exactly one winner, every team-round a side, every plant a site, every map's rounds add up, every map one winner.

## 5. Data scale

From [data_scale.json](proof_results/data_scale.json): 857 VALORANT series listed, 856 ingested; 1969 maps and 40278
rounds counted (80556 team-rounds); 297506 kills; 54994 plants; 160 team ids; 2025-01-16T22:00:00Z to
2026-09-02T23:30:00Z. Left out or fixed: 98 of 2081 games GRID marked invalid (in 39 series where every game is
invalid); series 2855902, which has no games; 14 maps whose round winners do not add up to a legal score; 12 maps
renumbered in play order. Ingest notes: rolled back 78 series, 86 rounds; rounds replayed 101 series, 442 rounds.

## 6. Ability casts and the economy

The ability supplement is now in the store ([data_scale.json](proof_results/data_scale.json) `ability_casts`):
1388106 casts from 856 series. Every counted map has casts (1969 of 1969), so every one of the 80556 team-rounds can
be checked for an ability. Left out: 123591 casts after the round was already won, 4627 in games the store does not
hold, 509 before a map's first round. 0.238 of the casts are in the buy phase; 0.9992 are also in GRID's own feed.
Seven ability ids never appear among the store's casts (six ultimates and Reyna's Dismiss), so a claim about one of
them is CAN'T OBSERVE. Every ability id in the store belongs to the agent `proveit/abilities.py` gives it.

The data has where the caster stood, not where the ability landed, so a cast claim counts whether and when a team
used an ability, never where it went. Each round also knows the team's previous round of the same half (won or
lost, and the team's own buy), which gives "after losing a round", "after an eco" and "thrifty" claims.

A second doc goes through `/api/check` in the proof run ([upgrades.json](proof_results/upgrades.json)):

| Line | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---:|---:|---:|---:|
| Their Sova recons early on attack. | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |
| They smoke in the buy phase on defense. | CONTRADICTED | 242 of 760 rounds | 0.318 | 0.291-0.347 | 0.323 (2189 of 6775) |
| Their Viper mollies after the plant. | CONTRADICTED | 17 of 241 rounds | 0.071 | 0.048-0.103 | 0.112 (247 of 2196) |
| They force after losing a round. | CONTRADICTED | 205 of 596 rounds | 0.344 | 0.313-0.377 | 0.337 (2031 of 6021) |
| They get a lot of thrifties. | TOO FEW ROUNDS | 23 of 81 rounds | 0.284 | 0.210-0.372 | 0.199 (142 of 713) |

"Early" is the first 20 s, buy phase included; "force" is a semi-eco or semi-buy; a thrifty is a round won on an eco
or semi-eco against a full buy (rules.md sections 1, 2 and 2b). None of the 91 eval lines uses these words, so the
eval scores above say nothing about how well they are read.

Every card now ends with a coach's call and one action built from its own numbers, e.g. "Don't plan for it: planted
B in 12 of 34 rounds (35%), not "usually" (at least 50%)."

## 7. The minimap

An open card in the local app draws where its counted rounds happened, one schematic per map. The proof run asks
`/api/minimap` for every card of both docs and keeps counts only ([demo.json](proof_results/demo.json) and
[upgrades.json](proof_results/upgrades.json), `minimap` on each card):

| Line | What is drawn | Rounds placed | Points (claim held) | On the drawn floor | Maps |
|---|---|---:|---:|---:|---:|
| They are strong on defense. | Where the spike went down, in the counted rounds that had a plant | 495 of 760 | 495 (191) | 495 of 495 | 11 |
| They are strong on Ascent. | A claim about whole maps has no positions to draw. | | | | |
| They go B after winning the pistol on attack. | Where the spike went down, in the counted rounds that had a plant | 34 of 34 | 34 (12) | 34 of 34 | 11 |
| They win most pistol rounds against Cloud9. | Where the spike went down, in the counted rounds that had a plant | 9 of 14 | 9 (7) | 9 of 9 | 6 |
| They love to fake A before hitting B. | not drawn (CAN'T OBSERVE) | | | | |
| Their Sova recons early on attack. | Where the caster stood for each cast that made the claim hold (not where it landed) | 141 of 169 | 141 (141) | 136 of 141 | 6 |
| They smoke in the buy phase on defense. | Where the caster stood for each cast that made the claim hold (not where it landed) | 242 of 760 | 261 (261) | 261 of 261 | 11 |
| Their Viper mollies after the plant. | Where the caster stood for each cast that made the claim hold (not where it landed) | 17 of 241 | 17 (17) | 17 of 17 | 5 |
| They force after losing a round. | Where the spike went down, in the counted rounds that had a plant | 407 of 596 | 407 (132) | 407 of 407 | 11 |
| They get a lot of thrifties. | Where the spike went down, in the counted rounds that had a plant | 50 of 81 | 50 (14) | 50 of 50 | 11 |

A round that is counted but not placed has nothing to draw: no plant, or (for a cast claim) no cast that made the
claim hold, so a cast card draws only the rounds where it held. A round can give more than one point (two smokes).
Every plant point falls on the drawn floor; 5 of the 141 Sova cast points fall just off it.

The outlines are not map images. Derive draws each map's floor from the store's own kill and buy-phase cast
positions: 13 maps, each from 1429 to 182539 positions ([data_scale.json](proof_results/data_scale.json)
`map_frames`). The attackers' spawn is at the bottom, which is not the in-game orientation, and walls, doors and
heights are not in the data. The hosted copy carries no minimap and no position (`tests/test_static.py`). For cast,
first-duel and opening-weapon cards it shows a binned chart instead (`proveit/charts.py`, `tests/test_charts.py`):
shaded cells on a 24-cell grid of the card's top map; the proof run keeps its map and counts (`chart` on each card).

## 8. Speed

From [timings.json](proof_results/timings.json), on the app's own route with the 7-line example doc (six cards, one
with a map chart): start-up 458.2 ms; the first Check 235.6 ms in the server (254.8 ms round trip); the next 10
Checks a median of 197.2 ms (max 217.2 ms). Python 3.12.10 on Windows.

## 9. Tests

[tests.json](proof_results/tests.json): `272 passed in 12.37s`, exit code 0. They run on synthetic fixtures and pass
with no data folder. The same tests and the eval gate (`--no-worse-than proof_results/eval.json`) run on every push in
[.github/workflows/eval.yml](.github/workflows/eval.yml).

## 10. Not done or not verified yet

- The four kinds of line in section 1d are refused, not read. The task for reading them is written and has not
  been run yet.
- No card in the proof docs is a first-kill or opening-weapon claim, so the minimap's first-duel positions are
  checked only by the synthetic tests (`tests/test_minimap.py`); the binned chart for them is checked on the live box
  by hand.
- The cast and economy claims are checked only on the proof doc above, the self-scout doc and the unit tests; no
  labelled eval lines cover them.
- The forward test scores 19 fixed lines, not the pundit lines (too few could be scored).
- `miks` has no role in `proveit/agents.py`, so it counts toward no role count.
- What still needs a person at the IDE (the DataGrip window, the MCP server in PyCharm AI Assistant, the optional
  Junie CI step) is listed in [JETBRAINS.md](JETBRAINS.md); the code side of each is built.
