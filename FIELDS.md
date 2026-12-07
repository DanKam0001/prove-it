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
| `prev_won` | 0 / 1 / empty on pistols and overtime | `won` of the previous round of the same half (rules.md section 1) |
| `prev_buy` | pistol, eco, semi-eco, semi-buy, full / empty on pistols and overtime | the team's own `buy` in the previous round of the same half |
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
`round_players` (one row per player per round: agent, loadout, money, weapons) and `teams`. The engine reads the two
derived tables and `casts`; the other raw ones are there for `run_sql` and DataGrip.

## casts: one row per ability cast

Loaded from `val-ability-supplements/` by `python -m proveit.store.casts` after ingest. Each cast is placed with the
store's own rounds and players, never the feed again.

| Field | Values | From the supplement |
|---|---|---|
| `series_id`, `game_id` | GRID ids | the supplement row |
| `round_num` | the store's round number | the round of that game whose buy phase began last at or before `occurred_at` |
| `t_s` | seconds after the barriers drop; negative in the buy phase | `occurred_at` minus the round's `round-ended-freezetime` |
| `player_id`, `team_id`, `agent` | the caster | `player_id`; team and agent from the caster's `round_players` row in that round |
| `side` | attack, defense | the team's side in that round |
| `ability`, `slot` | GRID ability id (`recon-bolt`, `dark-cover`, ...), slot (`ABILITY_1`, `GRENADE`, ...) | `ability`, `slot` |
| `x`, `y` | world coordinates of the **caster** | `interpolated.position`; when the frames around the cast are too far apart (`gap_exceeded`), the nearer frame's position |
| `site` | A, B, C | nearest site centre to (`x`, `y`), as for plants |
| `in_grid` | 0 / 1 | 1 when GRID's own feed also reports the cast |

`proof_results/data_scale.json` (`ability_casts`) gives the counts for the real store: casts kept and left out (and
why), maps with casts, the spread of `t_s`, the abilities never cast, and the abilities recorded in more than one slot.

- **Where the caster stood, not where the ability landed.** The supplement gives the caster's position and view, not
  the landing spot or what was hit. "They smoke B main" can at best be read as "a smoke was cast by someone standing
  near B", so claims about where utility went are CAN'T OBSERVE (rules.md section 3b). `x`, `y` and `site` are kept
  for the minimap, not for verdicts.
- **Left out.** A cast after its round was won (the end-of-round phase) or before the map's first round belongs to no
  round, and a cast in a game the store does not hold is dropped. Casts in a map derive left out (impossible score) are
  kept but never counted: every claim starts from `team_rounds`.
- **Long buy phases.** Some buy phases run for minutes (most likely a pause), so a few casts sit minutes before the
  barriers drop. They are still in the buy phase and count as such.
- **Never recorded.** Six ultimates and Reyna's Dismiss never appear in any supplement file (`NOT_RECORDED` in
  `proveit/abilities.py`), so a claim about one of them is CAN'T OBSERVE.
- **Slots.** A few abilities appear under more than one slot (listed in `data_scale.json`); Prove It matches on the
  ability id, never the slot. Harbor's `cascade` and `storm-surge` share a slot.
- **Coverage.** Only casts in a game with cast data are counted; a cast claim is measured over the team's rounds in
  those games (rules.md section 3b).

## map_frames: one row per map

Built by `python -m proveit.store.derive` and read only by the minimap, never by a verdict or the hosted copy.

| Field | Values | From |
|---|---|---|
| `map` | lowercase map name | every map in `team_maps` |
| `frame` | JSON: the box in world coordinates, the turn, `w` and `h`, the floor outline as an SVG path, `sites` and `spawns` placed on it, and `positions` | `kills` (killer and victim) and buy-phase `casts` on that map, binned into a 60-cell grid; a cell with at least 3 is floor. Sites from `proveit/sites.py`; each side's spawn is the median of its buy-phase casts |

`positions` is how many kill and cast positions the outline was drawn from; `proof_results/data_scale.json`
(`map_frames`) lists it per map. A map with no positions has an empty outline.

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
- **Not in the data**: where an ability landed or what it hit (the cast supplement has the caster's position only),
  six ultimates and Reyna's Dismiss (never in the supplement).
- **In the data, no detector yet**: lurks, rotations, setups and stacks, map pool share, weapon mixes, protecting a
  lead.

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
