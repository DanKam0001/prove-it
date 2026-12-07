# FIELDS: what Prove It can see

Every claim is checked against two tables built from the GRID VALORANT feeds into `local_data/rounds.sqlite` (a local
file, never committed). This page lists every field a claim can use, where in the GRID feed it comes from, and what the
data cannot tell us. Counts for the real store (series, rounds, dropped maps, site distances) are in
`proof_results/data_scale.json`, written by `python -m proveit.proof`.

`fields_check.sql` runs each field on one series (`2972913`) so a reader can check the numbers by hand in DataGrip or
`sqlite3`.

## team_rounds: one row per team per round

Each played round appears twice, once from each team's side.

| Field | Values | From the GRID feed |
|---|---|---|
| `series_id`, `game_id` | GRID ids | the series file, `games[].id` |
| `event`, `league` | e.g. `VCT Americas 2025`, `GC North America` | `val/series.csv` `event`; league = the event family (section "Leagues" below) |
| `played_on` | `YYYY-MM-DD` (UTC) | `meta/games.csv` `started_at` |
| `map` | abyss, ascent, bind, breeze, corrode, fracture, haven, icebox, lotus, pearl, split, summit, sunset | `games[].map.name` in the full state |
| `round_num` | 1, 2, ... in play order | position of the round among the map's rounds with a recorded winner (rules.md section 1) |
| `grid_round` | GRID's round number | `game-started-round` `round.sequenceNumber` |
| `half` | 1, 2, or empty in overtime | from `round_num` and `half_length` (rules.md) |
| `round_type` | pistol, post-pistol, bonus, regular, overtime | from `round_num` (rules.md section 1) |
| `team`, `team_id` | team name, GRID team id | `games[].teams[].id`, named from `meta/teams.csv`; a name covers every id carrying it |
| `opponent`, `opponent_id` | the other team | same |
| `side` | attack, defense | `games[].teams[].side` in the full state at `round-ended-freezetime` |
| `won` | 0 / 1 | actor of `team-won-round` |
| `pistol_won`, `post_pistol_won` | 0 / 1 / empty | `won` of the same half's pistol and post-pistol round |
| `buy`, `opp_buy` | pistol, eco, semi-eco, semi-buy, full | team `loadoutValue` in the full state at `round-ended-freezetime`, cut-offs in rules.md section 2 |
| `loadout`, `opp_loadout` | credits | same |
| `planted` | 0 / 1 | `player-completed-plantBomb` (minus any reversed by `player-!completed-plantBomb`) |
| `site` | A, B, C | nearest site centre to the planter's `state.game.position` (below) |
| `plant_s` | seconds after the barriers drop | `occurredAt` of the plant minus `occurredAt` of `round-ended-freezetime` |
| `plant_time` | fast, mid, late | `plant_s` against rules.md section 2b |
| `win_type` | opponentEliminated, bombDefused, bombExploded, timeExpired | `team-won-round` actor `stateDelta.round.winType` |
| `first_kill`, `first_death` | 0 / 1 | the round's first `player-killed-player` (after reversals): whose player got it |
| `first_kill_weapon` | ares, bandit, bucky, bulldog, classic, frenzy, ghost, guardian, judge, marshal, melee, odin, operator, outlaw, phantom, sheriff, shorty, spectre, stinger, vandal | key of the killer's `stateDelta.round.weaponKills` |
| `weapons` | `,vandal,operator,...,` | every weapon the team's five held in the full state at `round-ended-freezetime` |
| `agents` | `,jett,omen,...,` | `players[].character.id` in the same full state (the roster) |
| `duelists`, `initiators`, `controllers`, `sentinels` | 0-5 | `agents` mapped through `proveit/agents.py` |

## team_maps: one row per team per map

`series_id`, `game_id`, `event`, `league`, `played_on`, `map`, `team`, `team_id`, `opponent`, `opponent_id`,
`rounds_won`, `rounds_lost`, `won` (more rounds won than lost), `agents` (the five the team played in most rounds of the
map) and the four role counts.

## Raw tables

`series`, `games`, `rounds`, `kills` (every kill: weapon, first kill, killer side, killer and victim position),
`round_players` (one row per player per round: agent, loadout, money, weapons) and `teams`. The engine only reads the
two derived tables; the raw ones are there for `run_sql` and DataGrip.

## How a plant gets a site

GRID records where the spike was planted, not which site. `proveit/sites.py` holds one centre per site per map in
world coordinates (from public map callout data, typed in by hand; no map images are used). A plant belongs to the
nearest centre. For each plant the store also knows how much closer the nearest centre is than the next one;
`proof_results/data_scale.json` reports the smallest such ratio over every real plant, so a reader can see how close the
most ambiguous plant came to a different site.

## What the data does not hold

These claims get **CAN'T OBSERVE** with a reason instead of a rate (rules.md section 5, item 8):

- **Not in the data**: fakes, intent and plans, comms and calls, mentality, map bans and picks (the VALORANT feed has no
  veto events), anything about a named player (Prove It checks teams, sides, agents and roles only).
- **In the data, no detector yet**: lurks, rotations, setups and stacks, utility use, map pool share, weapon mixes,
  protecting a lead.

### The ability supplement

`val-ability-supplements/` gives, for each ability cast, **where the caster stood and where they were looking when they
cast it**. It does **not** give where the ability landed or what it hit. A claim such as "they smoke B main" can at best
be read as "a controller cast a smoke while looking towards B main", never as "a smoke landed in B main". Prove It does
not use the supplement for any verdict yet; utility claims are CAN'T OBSERVE, "in the data, no detector yet".

## Data caveats

- **Rolled-back games.** A map abandoned after a technical issue stays in the feed and is then reversed by
  `series-!started-game`. Its events are dropped; the replay is a new game id. Other reversal events
  (`team-!won-round`, `player-!killed-player`, `player-!completed-plantBomb`, ...) undo the event they name.
- **Two-session files.** Series `2855006`, `2890336` and `2885343` contain two feed sessions. Each game keeps its own
  `session`, and a game counts only if `meta/games.csv` marks its session valid.
- **Series GRID marked invalid.** The starter README says GRID ended 58 series with `valid: false` across both games
  (VALORANT and League of Legends). Their games carry `session_valid = False` and are left out.
- **Round numbers and impossible scores.** GRID sometimes starts a round, restarts it with no result and skips a round
  number. Rounds are renumbered in play order, keeping GRID's number in `grid_round`. A map whose recorded winners do
  not add up to a score a map can end on is left out whole. Both lists of game ids are in the store's `store_meta`
  table and their counts in `proof_results/data_scale.json`.
- **Movement sample rate.** In VCT Americas 2025, positions are sampled once a second instead of about five times. Plant
  and kill positions come from the event itself, so sites are unaffected; anything built on movement would be coarser
  there.
- **Times are UTC.** `played_on` is the UTC date the map started.
- **Agents without a role.** `miks` appears in the data with no role in `proveit/agents.py`; it counts toward no role.

## Leagues

The league base rate for a claim is the same query over every team in the leagues the team's rounds come from. Leagues
are VCT Americas 2025, Masters 2025 (Masters Toronto), GC Championship and one Game Changers league per region
(`GC Brazil`, `GC North America`, ...), with 2025 and 2026 together.
