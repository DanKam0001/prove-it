# Proof results

Made by `python -m proveit.proof` on 2026-12-07T12:57:27+00:00 (UTC). Every number below is copied from the JSON file named in its section heading.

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

- Start-up (name tables and grammar): 371.0 ms.
- First Check of the 6-line doc: 94.4 ms in the server, 110.3 ms round trip.
- Next 10 Checks: median 74.6 ms in the server (max 80.9 ms), median 89.5 ms round trip.

## Parser and stamps against the hand labels (eval.json)

The grammar was written with these lines in view: this is a development set, not a held-out test. Public and constructed lines are scored separately.

- all: lines parsed right 83/91 (91.2%); readings matched 97 of 104 hand readings (103 parsed); stamps agree 98/104 (94.2%) vs always-SUPPORTED 11/104 (10.6%).
- public: lines parsed right 59/67 (88.1%); readings matched 73 of 80 hand readings (79 parsed); stamps agree 74/80 (92.5%) vs always-SUPPORTED 10/80 (12.5%).
- constructed: lines parsed right 24/24 (100.0%); readings matched 24 of 24 hand readings (24 parsed); stamps agree 24/24 (100.0%) vs always-SUPPORTED 1/24 (4.2%).
- Store vs raw-feed counts on the hand readings: 104 of 104 identical.
- Lines the parser gets wrong: p15, p23, p25, p36, p43, p45, p50, p58.
- Cold run (parse + check every line): 2.727 s; this run used the cache: 0.011 s.

## Tests (tests.json)

`54 passed in 1.79s` (exit code 0).
