# Proof results

Made by `python -m proveit.proof` on 2026-12-07T13:09:14+00:00 (UTC). Every number below is copied from the JSON file named in its section heading.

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

## Check timings (timings.json)

- Start-up (name tables and grammar): 356.8 ms.
- First Check of the 6-line doc: 89.6 ms in the server, 104.7 ms round trip.
- Next 10 Checks: median 72.8 ms in the server (max 77.6 ms), median 87.4 ms round trip.

## Parser and stamps against the hand labels (eval.json)

The grammar was written with these lines in view: this is a development set, not a held-out test. Public and constructed lines are scored separately.

- all: lines parsed right 83/91 (91.2%); readings matched 97 of 104 hand readings (103 parsed); stamps agree 98/104 (94.2%) vs always-SUPPORTED 11/104 (10.6%).
- public: lines parsed right 59/67 (88.1%); readings matched 73 of 80 hand readings (79 parsed); stamps agree 74/80 (92.5%) vs always-SUPPORTED 10/80 (12.5%).
- constructed: lines parsed right 24/24 (100.0%); readings matched 24 of 24 hand readings (24 parsed); stamps agree 24/24 (100.0%) vs always-SUPPORTED 1/24 (4.2%).
- Store vs raw-feed counts on the hand readings: 104 of 104 identical.
- Lines the parser gets wrong: p15, p23, p25, p36, p43, p45, p50, p58.
- Stamps that disagree with the label (line#reading: label -> stamp given): p15#0: TOO FEW ROUNDS -> SUPPORTED; p25#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p36#0: TOO FEW ROUNDS -> CAN'T OBSERVE; p43#1: TOO FEW ROUNDS -> NO READING; p45#0: CONTRADICTED -> TRUE BUT NOT A TELL; p50#0: TOO FEW ROUNDS -> CAN'T OBSERVE.
- Cold run (parse + check every line): 2.685 s; this run used the cache: 0.011 s.

## Tests (tests.json)

`62 passed in 2.99s` (exit code 0).
