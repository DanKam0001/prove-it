# Parser task: "lose", rounds after the opening duel, and an agent's first kill

Found by pasting ordinary scouting notes into the live paste box on 27 Dec 2026. Four lines come back with a
confident call on the wrong count, which is worse than CAN'T OBSERVE:

| Line pasted | Counted today (Cloud9) | What the line means |
|---|---|---|
| They lose most rounds on an eco. | "were on an eco" 33 of 961 rounds | of their eco rounds, the share they lost |
| They win most rounds when they get the first kill. | "got the first kill" 471 of 961 | of the rounds where they got the first kill, the share they won |
| Their Jett gets the first kill. | "got the first kill" 471 of 961 (Jett dropped) | of the rounds they played Jett, the share where their Jett got the first kill |
| Their Operator gets the first kill on defense. | "got the first kill" (weapon dropped) | the first kill was made with the Operator (the existing `fk_weapon` measure) |

The data rules in `.junie/guidelines.md` come first. This worktree has no `local_data/` and no store on purpose:
everything here is built and tested on synthetic fixtures (`tests/synth.py`). Do not look for the store, the data
folder or any `.sqlite` file anywhere on this machine.

## 1. "lose" is a win claim with the complement rate

- rules.md section 4 first: add a short paragraph under the table. "lose, loses, lost, losing" as the line's own verb
  (not inside a condition such as "after losing the pistol", which is already read) reads as a win claim with the
  complement: "lose most / usually / no quantifier" = win at most `not_usually`; "lose almost always" = win at most
  `rarely`; "lose always" = win at most `never`; "rarely lose" = win at least `almost_always`; "never lose" = win at
  least `always`; a number ("lose 70%") = win about 30%. Check the rates in section 6 so each pair really is a
  complement, and say so in the paragraph.
- Parser: `proveit/parse/grammar.py` `_features`: today `win = T.has(WIN_WORD) or T.has(TAKE_WORD)` never sees
  "lose", so "They lose most rounds on an eco" falls through to the `buy` measure. A line whose own verb is a lose word
  gets `measure=WIN` with the complement claim; "on an eco", "eco rounds", "on a force" then narrow the rounds the way
  they already do for "win" (the `qual` branch).
- Must keep: "They win most rounds after losing the pistol" (pistol_loss condition, win measure); "after a lost
  round"; "lose the opening duel" / "die first" (the `first_death` measure); "they lose the pistol" (pistol round, win
  measure with the complement).

## 2. The opening duel as a condition

- rules.md section 3 (or wherever round conditions are listed) first: "when/after/if/once they get the first kill",
  "after getting the first kill", "with the first kill", "after winning the opening duel" = rounds where the team
  got the first kill (`first_kill = 1`); "after losing the opening duel", "when they die first", "after the first
  death" = rounds where the team died first (`first_death = 1`).
- Reading: a new key, for example `"opening": "kill"` or `"opening": "death"`, set only when a win (or lose) claim is
  made about those rounds. "They get the first kill" alone stays the `first_kill` measure.
- Engine (`proveit/engine.py`): the condition adds `first_kill = 1` or `first_death = 1` to the team query and to the
  league base-rate query alike, like the other filters.
- Card text (`proveit/describe.py`): say it in plain words, for example "won 380 of 471 rounds where they got the
  first kill".

## 3. An agent's first kill

- Store: `proveit/store/derive.py` builds `team_rounds` from the ingest's `rounds` table, which already has
  `fk_killer_id`, and `round_players` (one row per player per round with `agent`). Add a column `first_kill_agent`:
  the agent of the first killer in that round when the first killer is on this team, else NULL. Add it to FIELDS.md
  (field table) and show it for series 2972913 in `fields_check.sql`.
- Reading: a named agent with the first kill ("Their Jett gets the first kill", "Jett gets the opening pick on
  attack") gives `{"kind": "first_kill", "agent": "jett"}`. Count only the team's rounds where it played that agent
  (the `agents` column holds `,jett,omen,...,`); a hit is `first_kill_agent = 'jett'`. The league base rate is the same
  count over every team's rounds with that agent.
- A named weapon with the first kill ("Their Operator gets the first kill") is the existing `fk_weapon` measure.
- An agent name that is a player's ("Asuna on Neon") stays as today.

## Tests and checks

- Synthetic fixtures in `tests/synth.py` (add `fk_killer_id` and the players' agents there if they are missing),
  and one test per row of the table above plus the "must keep" lines, in a new `tests/test_parse_lose_opening.py`
  (parser) and `tests/test_engine_opening.py` (engine and store).
- Run every test: `python -m pytest -q`. Do not edit `eval/labels.json` or `eval/hunches.jsonl`; the cold eval and the
  proof are rerun outside this worktree with the store.
- Do not commit. At the end, list the files you changed and the test result.
