# Proof results

Made by `python -m proveit.proof` on 2026-12-07T14:26:11+00:00 (UTC). Every number below is copied from the JSON file named in its section heading.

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
| They smoke in the buy phase on defense. | Where the caster stood for each cast that made the claim hold (not where it landed) | 242 of 760 | 261 (261) | 261 of 261 | 11 |
| Their Viper mollies after the plant. | Where the caster stood for each cast that made the claim hold (not where it landed) | 17 of 241 | 17 (17) | 17 of 17 | 5 |
| They force after losing a round. | Where the spike went down, in the counted rounds that had a plant | 407 of 596 | 407 (132) | 407 of 407 | 11 |
| They get a lot of thrifties. | Where the spike went down, in the counted rounds that had a plant | 50 of 81 | 50 (14) | 50 of 50 | 11 |

## The LLM scouting report, stamped line by line (second_act.json)

No frozen report yet: `eval/second_act/report.json` does not exist (`python -m proveit.second_act --help`).

## Check timings (timings.json)

- Start-up (name tables and grammar): 387.0 ms.
- First Check of the 6-line doc: 105.0 ms in the server, 120.8 ms round trip.
- Next 10 Checks: median 78.9 ms in the server (max 82.3 ms), median 93.7 ms round trip.

## Parser and stamps against the hand labels (eval.json)

The grammar was written with these lines in view: this is a development set, not a held-out test. Public and constructed lines are scored separately.

- all: lines parsed right 83/91 (91.2%); readings matched 97 of 104 hand readings (103 parsed); stamps agree 98/104 (94.2%) vs always-SUPPORTED 11/104 (10.6%).
- public: lines parsed right 59/67 (88.1%); readings matched 73 of 80 hand readings (79 parsed); stamps agree 74/80 (92.5%) vs always-SUPPORTED 10/80 (12.5%).
- constructed: lines parsed right 24/24 (100.0%); readings matched 24 of 24 hand readings (24 parsed); stamps agree 24/24 (100.0%) vs always-SUPPORTED 1/24 (4.2%).
- Store vs raw-feed counts on the hand readings: 104 of 104 identical.
- Lines the parser gets wrong: p15, p23, p25, p36, p43, p45, p50, p58.
- Stamps that disagree with the label (line#reading: label -> stamp given): p15#0: TOO FEW ROUNDS -> SUPPORTED; p25#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p36#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p43#1: TOO FEW ROUNDS -> NO READING; p45#0: CONTRADICTED -> TRUE BUT NOT A TELL; p50#0: TOO FEW ROUNDS -> CAN'T OBSERVE.
- Cold run (parse + check every line): 3.013 s; this run used the cache: 0.012 s.

## Tests (tests.json)

`115 passed in 5.13s` (exit code 0).
