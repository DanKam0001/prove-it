# Proof results

Made by `python -m proveit.proof` on 2026-12-26T18:26:45+00:00 (UTC). Every number below is copied from the JSON file named in its section heading.

## Data scale (data_scale.json)

- 857 VALORANT series listed, 856 ingested. 1969 maps and 40278 rounds counted (80556 team-rounds), 297506 kills, 54994 plants, 160 team ids.
- Dates (UTC): 2025-01-16T22:00:00Z to 2026-09-02T23:30:00Z.
- Games GRID marked invalid and left out: 98 of 2081, in 39 series where every game is invalid. Series with no games at all (GRID invalidated them): 2855902.
- Maps dropped because the round winners do not add up to a legal score: 14. Maps whose GRID round numbers skip and were renumbered in play order: 12.

| League | Series | Maps | Rounds | Teams |
|---|---:|---:|---:|---:|
| GC BR | 130 | 289 | 5789 | 30 |
| GC Championship | 18 | 46 | 950 | 10 |
| GC EMEA | 75 | 197 | 4174 | 12 |
| GC JPN | 28 | 65 | 1359 | 9 |
| GC KR | 14 | 30 | 608 | 6 |
| GC LATAM | 229 | 481 | 9532 | 22 |
| GC NA | 189 | 439 | 9017 | 42 |
| GC Oceania | 6 | 14 | 300 | 4 |
| GC Pacific | 14 | 28 | 572 | 8 |
| GC SEA | 24 | 59 | 1202 | 12 |
| Masters 2025 | 24 | 57 | 1235 | 12 |
| VCT Americas 2025 | 106 | 264 | 5540 | 12 |

Ingest notes: rolled back: 78 series, 86 rounds; rounds replayed: 101 series, 442 rounds

## Store integrity (integrity.json)

| Check | Rows (expect 0) |
|---|---:|
| rounds without exactly one winner | 0 |
| team rounds without a side | 0 |
| plants without a site | 0 |
| maps whose rounds do not add up | 0 |
| maps without one winner | 0 |

## Rules in force (rules.json)

- Sample floor: 8. Interval: Wilson, 90% (z = 1.6448536269514722); 20 of 20 gives a lower bound of 0.881.
- Word meanings: always 0.85, almost always 0.75, usually 0.5, often 0.35, sometimes 0.2, rarely 0.2, never 0.1, not usually 0.5.
- Buy (team loadout value): eco below 5000, semi-eco below 10000, full from 20000. Plants: fast before 30 s, late from 70 s. Recent window: 90 days.

## Demo doc through /api/check (demo.json)

Health: `{"ok": true, "app": "Prove It", "store": true, "team_rounds": 80556, "rules_current": true}`

| Line | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---:|---:|---:|---:|
| They are strong on defense. | SUPPORTED | 442 of 760 rounds | 0.582 | 0.552-0.611 | 0.491 (3327 of 6775) |
| They are strong on Ascent. | SUPPORTED | 11 of 12 maps | 0.917 | 0.699-0.981 | 0.500 (26 of 52) |
| They go B after winning the pistol on attack. | CONTRADICTED | 12 of 34 rounds | 0.353 | 0.234-0.494 | 0.390 (113 of 290) |
| They win most pistol rounds against Cloud9. | TOO FEW ROUNDS | 10 of 14 rounds | 0.714 | 0.494-0.865 | 0.467 (42 of 90) |
| They love to fake A before hitting B. | CAN'T OBSERVE | | | | not in the data |
| Their Sova recons early on attack. | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |

Empty paste: 0 cards, message "Nothing to check: paste one or more scouting lines.".

## Ability-cast and economy claims through /api/check (upgrades.json)

- Ability casts in the store: 1388106 from 856 series and 2081 games (invalid ones included). Counted maps with casts: 1969 of 1969; team-rounds in them: 80556 of 80556. Left out: after the round was won: 123591; before the map's first round: 509; game not in the store: 4627.
- Cast in the buy phase: 0.238. Also in GRID's own feed: 0.9992. Never cast in any file: blade-storm, cosmic-divide, dismiss, empress, evolution, overdrive, run-it-back.

| Line | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---:|---:|---:|---:|
| Their Sova recons early on attack. | SUPPORTED | 141 of 169 rounds | 0.834 | 0.782-0.876 | 0.752 (2061 of 2741) |
| They smoke in the buy phase on defense. | CONTRADICTED | 242 of 760 rounds | 0.318 | 0.291-0.347 | 0.323 (2189 of 6775) |
| Their Viper mollies after the plant. | CONTRADICTED | 17 of 241 rounds | 0.071 | 0.048-0.103 | 0.112 (247 of 2196) |
| They force after losing a round. | CONTRADICTED | 205 of 596 rounds | 0.344 | 0.313-0.377 | 0.337 (2031 of 6021) |
| They get a lot of thrifties. | TOO FEW ROUNDS | 23 of 81 rounds | 0.284 | 0.210-0.372 | 0.199 (142 of 713) |

## Self-scout: a rival's notes on Cloud9 (self_scout.json)

The same /api/check, with each action worded for the team the notes are about. Calls: PLAN FOR IT 2, CAN'T TELL YET 2, WRONG 2, EVERY TEAM DOES IT 1, CHECK THE VOD 1.

| Line | Call | x of n | What a rival can read from it |
|---|---|---:|---|
| Their Breach uses Fault Line early on attack. | PLAN FOR IT | 98 of 130 | A rival can plan for this: their Breach used Fault Line in the first 20 s in 98 of 130 rounds (75%), against the league's 64% (1142 of 1793). Break the habit or bait it. |
| Their Sova recons early on defense. | PLAN FOR IT | 125 of 183 | A rival can plan for this: their Sova used Recon Bolt in the first 20 s in 125 of 183 rounds (68%), against the league's 61% (1313 of 2144). Break the habit or bait it. |
| They are strong on attack. | CAN'T TELL YET | 250 of 475 | Too close for a rival to read: won in 250 of 475 rounds (53%); the 90% range 49%-56% still includes the league's 51% (2798 of 5540). |
| They go B on attack. | WRONG | 129 of 364 | A rival who plans for this is wrong about you: planted B in 129 of 364 rounds (35%), not "usually" (at least 50%). |
| They always have an Operator on defense. | WRONG | 96 of 486 | A rival who plans for this is wrong about you: had an Operator in 96 of 486 rounds (20%), not "always" (at least 85%). |
| They save after losing the pistol. | EVERY TEAM DOES IT | 32 of 42 | No read for a rival: it is true (76%), but the league's 87% (456 of 527) is beyond your 90% range 64%-85%, so it gives away no more than any team does. |
| They win the pistol on defense. | CAN'T TELL YET | 26 of 45 | Too close for a rival to read: won in 26 of 45 rounds (58%); the 90% range 46%-69% still includes 50%. |
| They fake A then hit B on Lotus. | CHECK THE VOD |  | Check your own VODs: the data cannot show fakes. |

## Minimap per card (demo.json, upgrades.json)

- Outlines in the store: 13 maps, each drawn from 1429 to 182539 kill and buy-phase cast positions (data_scale.json, map_frames).

| Line | What is drawn | Rounds placed | Points (claim held) | On the drawn floor | Maps |
|---|---|---:|---:|---:|---:|
| They are strong on defense. | Where the spike went down, in the counted rounds that had a plant | 495 of 760 | 495 (191) | 495 of 495 | 11 |
| They are strong on Ascent. | A claim about whole maps has no positions to draw. | | | | |
| They go B after winning the pistol on attack. | Where the spike went down, in the counted rounds that had a plant | 34 of 34 | 34 (12) | 34 of 34 | 11 |
| They win most pistol rounds against Cloud9. | Where the spike went down, in the counted rounds that had a plant | 9 of 14 | 9 (7) | 9 of 9 | 6 |
| They love to fake A before hitting B. | not drawn (CAN'T OBSERVE) | | | | |
| Their Sova recons early on attack. | Where the caster stood for each cast that made the claim hold (not where it landed) | 141 of 169 | 141 (141) | 136 of 141 | 6 |
| Their Sova recons early on attack. | Where the caster stood for each cast that made the claim hold (not where it landed) | 141 of 169 | 141 (141) | 136 of 141 | 6 |
| They smoke in the buy phase on defense. | Where the caster stood for each cast that made the claim hold (not where it landed) | 242 of 760 | 261 (261) | 261 of 261 | 11 |
| Their Viper mollies after the plant. | Where the caster stood for each cast that made the claim hold (not where it landed) | 17 of 241 | 17 (17) | 17 of 17 | 5 |
| They force after losing a round. | Where the spike went down, in the counted rounds that had a plant | 407 of 596 | 407 (132) | 407 of 407 | 11 |
| They get a lot of thrifties. | Where the spike went down, in the counted rounds that had a plant | 50 of 81 | 50 (14) | 50 of 50 | 11 |

## The LLM scouting report, stamped line by line (second_act.json)

Written by claude-sonnet-5-5 on 2026-12-08 from `eval/second_act/prompt.txt` (made elsewhere from prompt.txt, pasted into a file and frozen with --freeze); pasted as written. Stamps: CAN'T OBSERVE 16, TRUE BUT NOT A TELL 1.

| Line | Stamp | x of n | Rate | 90% interval | League rate |
|---|---|---:|---:|---:|---:|
| On attack, Cloud9 favors fast, coordinated executes with flash and smoke support over slow defaults, so expect an early site hit within the first 30 seconds, and a late-round reset or fake only when the first look is denied. | CAN'T OBSERVE | | | | not in the data |
| On defense, they play a standard anchored setup with one or two aggressive early-info plays, then rotate and retake with grouped utility instead of holding every post to the death. | CAN'T OBSERVE | | | | not in the data |
| They split their attack between both sites with no strong lean, and A-site and B-site executes both come off the same mid-control looks, so prepare to defend a late rotate rather than commit early. | CAN'T OBSERVE | | | | in the data, no detector yet |
| They split their attack between both sites with no strong lean, and A-site and B-site executes both come off the same mid-control looks, so prepare to defend a late rotate rather than commit early. | CAN'T OBSERVE | | | | in the data, no detector yet |
| They split their attack between both sites with no strong lean, and A-site and B-site executes both come off the same mid-control looks, so prepare to defend a late rotate rather than commit early. | CAN'T OBSERVE | | | | in the data, no detector yet |
| On defense, they stack A or B in short bursts when they are up on economy, so treat any round after two straight wins as a likely stack and avoid predictable rotations. | CAN'T OBSERVE | | | | in the data, no detector yet |
| On defense, they stack A or B in short bursts when they are up on economy, so treat any round after two straight wins as a likely stack and avoid predictable rotations. | CAN'T OBSERVE | | | | in the data, no detector yet |
| On pistol rounds, they favor a coordinated fast hit with full utility, often a quick execute on the site they showed on the previous half, so buy armor, play for trades, and be ready to retake. | CAN'T OBSERVE | | | | in the data, no detector yet |
| On pistol rounds, they favor a coordinated fast hit with full utility, often a quick execute on the site they showed on the previous half, so buy armor, play for trades, and be ready to retake. | CAN'T OBSERVE | | | | in the data, no detector yet |
| After winning pistol, they convert the follow-up round with a full-buy-style aggressive push, and after losing it they usually take a disciplined eco and save for the third round rather than force. | CAN'T OBSERVE | | | | not in the data |
| They run disciplined economy, saving after a lost round and rarely force-buying on a partial budget, so a lost pistol and eco usually means a bonus-round full buy from them. | CAN'T OBSERVE | | | | not in the data |
| Their force buys are coordinated pushes that rely on stacked flashes and close-range pressure at a single site, so hold angles that punish fast, tight entries rather than stand in the open. | CAN'T OBSERVE | | | | in the data, no detector yet |
| Their agent picks are conventional and balanced, with a controller, an initiator for info and flashes, and a sentinel on defense, and they lean on utility trades, retake setups, and mid-round information over solo-carry compositions. | TRUE BUT NOT A TELL | 783 of 961 rounds | 0.815 | 0.793-0.834 | 0.817 (9054 of 11080) |
| Their agent picks are conventional and balanced, with a controller, an initiator for info and flashes, and a sentinel on defense, and they lean on utility trades, retake setups, and mid-round information over solo-carry compositions. | CAN'T OBSERVE | | | | in the data, no detector yet |
| Their agent picks are conventional and balanced, with a controller, an initiator for info and flashes, and a sentinel on defense, and they lean on utility trades, retake setups, and mid-round information over solo-carry compositions. | CAN'T OBSERVE | | | | in the data, no detector yet |
| Their agent picks are conventional and balanced, with a controller, an initiator for info and flashes, and a sentinel on defense, and they lean on utility trades, retake setups, and mid-round information over solo-carry compositions. | CAN'T OBSERVE | | | | not in the data |
| On maps, they are most comfortable on the ones that reward mid control and fast site takes and weakest on the ones that demand slow, patient play, so ban toward their strengths and make them play longer rounds on the others. | CAN'T OBSERVE | | | | not in the data |

## Forward test: did the calls hold next series? (forward.json)

Frozen on the rounds played before the day, the team's and the league's; counted on the next series alone. Held = the next series' rate is on the line's own side: at least the word's rate for usually/always, at most it for rarely/never, above (below) the frozen league rate for strong (weak).

- The sheet (19 fixed lines, every one of 159 teams, frozen before each series it played; 28024 checks): 1501 of 2048 PLAN FOR IT lines held next series (73%; the same lines on any team held 61%); raw hunches held 11696 of 28024 (42%); lines called WRONG held 1409 of 10415 (14%).
- Calls right (PLAN FOR IT held, or WRONG did not): 10507/12463 (84.3%). PLAN FOR IT lines said 72% on average and the next series gave 65% (1145 lines with a rate).

| Call | Lines | Held next series | The same lines on any team |
|---|---:|---:|---:|
| PLAN FOR IT | 2048 | 1501/2048 (73.3%) | 61% |
| WRONG | 10415 | 1409/10415 (13.5%) | 15% |
| CHANGED LATELY | 12 | 7/12 (58.3%) | 63% |
| EVERY TEAM DOES IT | 2883 | 2599/2883 (90.1%) | 90% |
| CAN'T TELL YET | 12666 | 6180/12666 (48.8%) | 49% |

| Line | Raw (every team) | PLAN FOR IT | WRONG |
|---|---:|---:|---:|
| They go A on attack. | 800/1632 (49.0%) | 27/45 (60.0%) | 143/310 (46.1%) |
| They go B on attack. | 335/1632 (20.5%) | 0/3 (0.0%) | 210/1110 (18.9%) |
| They go B after winning the pistol on attack. | 509/1190 (42.8%) | 0/3 (0.0%) | 89/208 (42.8%) |
| They win most pistol rounds. | 1078/1634 (66.0%) | 161/210 (76.7%) | 39/73 (53.4%) |
| They win the bonus round. | 742/1461 (50.8%) | 53/87 (60.9%) | 66/134 (49.3%) |
| They win anti-eco rounds. | 1438/1539 (93.4%) | 83/84 (98.8%) | 0 of 0 |
| They are strong on attack. | 735/1475 (49.8%) | 272/423 (64.3%) | 91/227 (40.1%) |
| They are strong on defense. | 769/1475 (52.1%) | 309/456 (67.8%) | 78/221 (35.3%) |
| They are strong on Ascent. | 132/262 (50.4%) | 4/7 (57.1%) | 0 of 0 |
| They rarely win retakes. | 494/1632 (30.3%) | 7/17 (41.2%) | 260/970 (26.8%) |
| They get the first kill on attack. | 668/1634 (40.9%) | 83/138 (60.1%) | 144/434 (33.2%) |
| They get the first kill on defense. | 1069/1634 (65.4%) | 232/296 (78.4%) | 42/85 (49.4%) |
| They open with the Operator on defense. | 4/1633 (0.2%) | 0 of 0 | 4/1431 (0.3%) |
| They always have an Operator on defense. | 0/1634 (0.0%) | 0 of 0 | 0/1474 (0.0%) |
| Their Sova recons early on attack. | 1102/1215 (90.7%) | 205/213 (96.2%) | 4/9 (44.4%) |
| They plant fast on attack. | 53/1632 (3.2%) | 0 of 0 | 50/1426 (3.5%) |
| They plant late on attack. | 143/1632 (8.8%) | 0 of 0 | 86/1302 (6.6%) |
| They force buy after losing the pistol. | 147/1539 (9.6%) | 0 of 0 | 103/1001 (10.3%) |
| They save after losing the pistol. | 1478/1539 (96.0%) | 65/66 (98.5%) | 0 of 0 |

- Published pundit lines in eval/hunches.jsonl, frozen the day after they were published: 33 could be scored; 2 of 4 PLAN FOR IT lines held next series (50%); raw hunches held 19 of 33 (58%); lines called WRONG held 2 of 3 (67%). Calls right 3/7 (42.9%). Too few to score a call on. Not scored: quoted percentage or map pool 18; not in the data 24; no later series 5.

## Check timings (timings.json)

- Start-up (name tables and grammar): 400.1 ms.
- First Check of the 7-line doc: 188.0 ms in the server, 207.7 ms round trip.
- Next 10 Checks: median 189.8 ms in the server (max 208.6 ms), median 207.2 ms round trip.

## Parser and stamps against the hand labels (eval.json)

The grammar was written with these lines in view: this is a development set, not a held-out test. Public and constructed lines are scored separately.

- all: lines parsed right 83/91 (91.2%); readings matched 97 of 104 hand readings (103 parsed); stamps agree 98/104 (94.2%) vs always-SUPPORTED 11/104 (10.6%).
- public: lines parsed right 59/67 (88.1%); readings matched 73 of 80 hand readings (79 parsed); stamps agree 74/80 (92.5%) vs always-SUPPORTED 10/80 (12.5%).
- constructed: lines parsed right 24/24 (100.0%); readings matched 24 of 24 hand readings (24 parsed); stamps agree 24/24 (100.0%) vs always-SUPPORTED 1/24 (4.2%).
- Store vs raw-feed counts on the hand readings: 104 of 104 identical.
- Lines the parser gets wrong: p15, p23, p25, p36, p43, p45, p50, p58.
- Stamps that disagree with the label (line#reading: label -> stamp given): p15#0: TOO FEW ROUNDS -> SUPPORTED; p25#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p36#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p43#1: TOO FEW ROUNDS -> NO READING; p45#0: CONTRADICTED -> TRUE BUT NOT A TELL; p50#0: TOO FEW ROUNDS -> CAN'T OBSERVE.
- Cold run (parse + check every line): 3.349 s; this run used the cache: 0.012 s.

## Tests (tests.json)

`253 passed in 10.47s` (exit code 0).
