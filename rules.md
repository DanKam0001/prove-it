# Prove It: fixed rules

These rules are fixed before any claim is checked. The engine reads every number below from the TOML block at the end
of this file (`proveit/rules.py` is the only loader); no threshold lives anywhere else in the code. Changing a rule
means changing this file in a commit, so the history shows when it changed and why.

## 0. What gets counted

Most claims count rounds. Claims about whole maps (map wins, agent compositions) count maps, one per team per game.
A claim is always about one team; a player named in a claim is not checked (CAN'T OBSERVE, "about a player").

## 1. What a round is

- A round counts only if GRID recorded its winner, its game belongs to a feed session GRID marked valid
  (`meta/games.csv` `session_valid`), and its game was not rolled back (`series-!started-game`).
- A map counts only if its recorded round winners add up to a score a map can end on: first to `half_length + 1`
  with the loser at least two behind, or a two-round overtime margin. Maps that fail this are left out whole.
- Rounds are numbered in the order they were played. When GRID skips a round number (a round started and was
  restarted with no result), the numbers are closed up, so round 13 is always the second-half pistol.
- A team's **side** is the side GRID gives it in the full state at the end of the buy phase.
- The **pistol** is the first round of each regulation half (rounds 1 and 13). The **post-pistol round** is the second
  round of a half (2 and 14). The **bonus window** is the third round of a half (3 and 15). Overtime rounds (25 and
  later) belong to no half and are never pistol, post-pistol or bonus rounds.
- "After a pistol win" means the post-pistol round of a half whose pistol the team won. "After a pistol loss" is the
  same for a half whose pistol it lost.
- "After a round win" ("after a round loss") means any round, pistols aside, whose previous round in the same half
  the team won (lost). "After an eco" means any round whose previous round in the same half was the team's own eco.
  Pistols and overtime rounds have no previous round of their half, so these never count them.

## 2. Buy types

Buy type is read from the team's total loadout value at the end of the buy phase (`round-ended-freezetime`), the same
cut-offs public VALORANT economy tables use:

| Buy type | Team loadout value |
|---|---|
| eco | below `eco_max` |
| semi-eco | from `eco_max` to below `semi_eco_max` |
| semi-buy | from `semi_eco_max` to below `full_min` |
| full | `full_min` or more |

Pistol rounds are always buy type `pistol`. Behaviour words map onto buy types:

- **force / force buy**: `semi-eco` or `semi-buy` (spending without a full buy).
- **save / eco**: `eco`.
- **full buy**: `full`.
- **anti-eco round**: the post-pistol round of a half whose pistol the team won.
- **bonus round**: the bonus window of a half in which the team won both the pistol and the post-pistol round;
  "converting the bonus" means winning it.
- **thrifty**: a round the team won on `eco` or `semi-eco` while the opponent was on `full`. A thrifty claim is a win
  claim over those rounds only.

## 2b. Round clock

Times are seconds after the buy phase ends (`round-ended-freezetime`), so 0 is when the barriers drop.
A **fast** plant comes before `fast_plant_max_s`; a **late** plant comes at `late_plant_min_s` or after.

An ability used in the buy phase has a negative time. An ability used **early** ("early", "right away", "out of
spawn") comes before `early_cast_s`, buy phase included; "in the first N seconds" means before N; "in the buy phase"
means before 0. On a round with a plant, "post-plant" and "on retakes" mean at or after the plant time.

A cast belongs to the round whose buy phase began last before it. A cast after that round was won, or before the map's
first round, belongs to no round and is not counted.

## 3. Sites

GRID gives the plant position, not the site. A plant belongs to the nearest site centre in `proveit/sites.py`. A site
claim is measured over the team's attack rounds **with a plant**: rounds with no plant say nothing about where the team
went, so they are left out and the card says so.

## 3b. What each claim counts

Each claim picks the team's rounds (or maps) that fit its conditions, then counts the ones where the thing happened:

| Claim is about | Counted rounds | A round matches when |
|---|---|---|
| winning | the team's rounds | the team won it |
| winning maps | the team's maps | the team won more rounds of the map |
| a map pool | the team's pool rows (maps played at least `pool.min_games` times in one league, one row per league and map) | the team won more of those maps than it lost |
| planting | the team's rounds | the spike was planted (by whichever team attacked) |
| a site | the team's attack rounds with a plant | the plant was at that site |
| first kills | the team's rounds | the team got the round's first kill |
| first deaths | the team's rounds | the opponent got the round's first kill |
| opening with a weapon | rounds where the team got the first kill | that kill was with the weapon |
| having a weapon | the team's rounds | a player on the team carried it when the buy phase ended |
| plant timing | the team's attack rounds with a plant | the plant was fast / late (section 2b) |
| the team's buy | the team's rounds | the team's buy type is the one named |
| the opponent's buy | the team's rounds | the opponent's buy type is the one named |
| playing agents | the team's maps | every named agent is in the team's five |
| a role count | the team's maps | the team's five has that many agents of the role (`proveit/agents.py`) |
| an agent having a weapon | the team's rounds with that agent | that agent carried it when the buy phase ended |
| using an ability | the team's rounds in games with cast data (with the named agent, if one is named) | a player on the team used one of the abilities, in the time window if one is named (section 2b) |

An ability word means every ability of that kind (`proveit/abilities.py`: smoke, flash, molly, wall, trap, drone, dog,
stun, heal, recon, teleport, dash), or only the named agent's. An agent's ultimate can be counted only when the cast
data records it: six never appear (`NOT_RECORDED`), so "ultimates" with no agent named is CAN'T OBSERVE (a team's
ultimate count would miss them). The data has where the caster stood, not where the ability landed, so a claim about
where utility went ("smokes A", "mollies the spike") is CAN'T OBSERVE.

A team is every GRID team id carrying that team's name. The round's date is its game's start time (UTC).

## 4. Word meanings

A claim's quantifier fixes the rate it asserts. A claim with no quantifier ("they go B after winning pistol") means
`usually`. A negated claim with no quantifier ("they don't force") means `not_usually`.

| Word(s) | Claim | Rate |
|---|---|---|
| always, every time, all the time | at least | `always` |
| almost always, nearly always, most of the time | at least | `almost_always` |
| usually, mostly, most, tends to, likes to, loves to, prefers, generally, no quantifier | at least | `usually` |
| often, frequently, a lot | at least | `often` |
| sometimes, can | at least | `sometimes` |
| rarely, seldom, hardly ever | at most | `rarely` |
| never, not once | at most | `never` |
| no quantifier, negated | at most | `not_usually` |
| a number ("70%", "9 of 10", a score such as "8-4") | about | that number (a score x-y is x / (x + y)) |
| strong, good, great, best, dominant, excels (vs the league) | above | league base rate |
| weak, bad, poor, worst, struggles (vs the league) | below | league base rate |
| more than other teams, more than most teams, more than the league, more often than other teams, more than anyone | above | league base rate |
| less than other teams, less often than other teams, less than most teams, less than the league | below | league base rate |
| big, bigger, biggest, deep, deeper, wide, wider, broad, versatile, strong, good, better, best, great (with map pool) | above | league base rate |
| small, smaller, shallow, narrow, thin, weak, bad, worse, worst, limited (with map pool) | below | league base rate |

## 5. Stamps

Let `x` of `n` rounds match, `p = x / n`, and `[lo, hi]` be the 90% Wilson score interval (`z` below). The league base
rate `b` is the same query over every team in the leagues the team's rounds come from.

1. `n` below `sample_floor` -> **TOO FEW ROUNDS** (no rate verdict is shown).
2. Claim "at least t": `lo >= t` -> **SUPPORTED**; `hi < t` -> **CONTRADICTED**; otherwise **TOO FEW ROUNDS**
   (the interval still straddles the claimed rate).
3. Claim "at most t": `hi <= t` -> **SUPPORTED**; `lo > t` -> **CONTRADICTED**; otherwise **TOO FEW ROUNDS**.
4. Claim "about v": `v` inside `[lo, hi]` -> **SUPPORTED**; otherwise **CONTRADICTED**.
5. Claim "above the league": `lo > b` -> **SUPPORTED**; `hi < b` -> **CONTRADICTED**; otherwise **TOO FEW ROUNDS**.
   "Below the league" is the mirror image.
6. A SUPPORTED threshold claim whose 90% interval also contains `b`, or sits below `b` on the claim's own side (for
   "at least t": `b >= lo`; for "at most t": `b <= hi`), becomes **TRUE BUT NOT A TELL**: the habit is real but
   every team in the league does it about as often or more, so it tells a coach nothing about this opponent. (The league's
   own interval is so narrow, with thousands of rounds, that testing the team's rate against it would almost never fire;
   testing the league rate against the team's interval asks the useful question.)
7. **STALE**: the same claim is checked again on the team's last `recent_days` days of data (counted back from the
   team's latest round in the data). If that window has at least `sample_floor` rounds and gives SUPPORTED where the
   whole record gives CONTRADICTED, or the other way round, the stamp is STALE. A thinner recent window is shown on the
   card but never changes the stamp. STALE is checked last and replaces any other stamp. A claim that already asks
   about recent play ("lately", "recently") is checked on that window only and is never STALE.
8. **CAN'T OBSERVE**: the claim names something GRID does not record (`not in the data`: fakes, intent, plans, comms,
   calls, mentality, map bans and picks) or something it records that has no detector yet (`in the data, no detector
   yet`: lurks, rotations, setups, utility in general with no ability or agent named, a team's ultimates, a single map's
   place in a pool (map pool share), weapon mixes, protecting a lead). It never gets a rate.
   A claim about one named player gets `about a player`: Prove It checks teams, sides, agents and roles only.

Every card also carries one **prepare** line, filled in from that card's own numbers by a fixed template per stamp (no
model writes it): SUPPORTED says prepare for it, with the interval; CONTRADICTED says prepare instead for the rate the
rounds show; TRUE BUT NOT A TELL gives the league rate it sits beside; STALE gives the recent window; TOO FEW ROUNDS
says what is missing (rounds, or an interval that still contains the claimed rate); CAN'T OBSERVE says to prepare from
VOD and why.

## 5b. Reading a line

- A line can hold several claims ("won the pistol and the anti-eco"); each is checked on its own, in order.
- The team is the subject: the team named at the start of the claim, or, when the claim opens without one ("they",
  "the team", "the defense"), the team the document is about. Any other team named in the line is the opponent, and
  only rounds against it count.
- A map counts only when the line names it, or says "the map" in a document section about one map.
- "The second pistol" is the pistol of the second half; "the pistol round" with no half means both pistols.
- A score for a half ("ended the half 8-4") is a rate of x / (x + y) on that side; a map score ("went 5-1 on Split")
  is a map-win rate.

## 6. Machine-readable rules

```toml
sample_floor = 8
interval_z = 1.6448536269514722   # two-sided 90%
recent_days = 90

[buy]
eco_max = 5000
semi_eco_max = 10000
full_min = 20000

[pool]
min_games = 2

[quantifiers]
always = 0.85
almost_always = 0.75
usually = 0.5
often = 0.35
sometimes = 0.2
rarely = 0.2
never = 0.1
not_usually = 0.5

[rounds]
half_length = 12
pistol_in_half = 1
post_pistol_in_half = 2
bonus_in_half = 3

[time]
fast_plant_max_s = 30
late_plant_min_s = 70
early_cast_s = 20
```

`always` is 0.85 rather than 1.0 and `never` 0.1 rather than 0: with a 90% interval, a perfect 20 of 20 has a lower bound
of 0.88, so a literal 100% could never be SUPPORTED on any real sample. Coaches say "always" for habits, not laws.
