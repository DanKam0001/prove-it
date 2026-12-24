-- fields_check.sql: every field in FIELDS.md, run on one series (2972913) so it can be checked by hand.
-- Open local_data/rounds.sqlite in DataGrip (or `sqlite3 local_data/rounds.sqlite < fields_check.sql`).

-- 1. Maps and scores: one row per team per map.
SELECT game_id, map, played_on, team, opponent, rounds_won, rounds_lost, won, agents,
       duelists, initiators, controllers, sentinels
FROM team_maps WHERE series_id = '2972913' ORDER BY played_on, game_id, team;

-- 2. Round numbering: play order vs GRID's own number, half and round type.
SELECT game_id, round_num, grid_round, half, round_type, count(*) AS teams
FROM team_rounds WHERE series_id = '2972913'
GROUP BY game_id, round_num ORDER BY game_id, round_num;

-- 3. Sides and winners: each round once from each side; exactly one of the two rows won.
SELECT game_id, round_num, group_concat(team || ':' || side || ':' || won, ' | ') AS sides, sum(won) AS winners
FROM team_rounds WHERE series_id = '2972913'
GROUP BY game_id, round_num HAVING winners <> 1 OR count(*) <> 2;  -- expect no rows

-- 4. Pistol and post-pistol results carried onto each round of the half.
SELECT game_id, team, half, round_num, round_type, won, pistol_won, post_pistol_won
FROM team_rounds WHERE series_id = '2972913' AND round_type IN ('pistol', 'post-pistol', 'bonus')
ORDER BY game_id, team, round_num;

-- 5. Buy types from team loadout value at the end of the buy phase.
SELECT team, buy, count(*) AS rounds, min(loadout) AS min_loadout, max(loadout) AS max_loadout
FROM team_rounds WHERE series_id = '2972913'
GROUP BY team, buy ORDER BY team, min_loadout;

-- 6. Plants: site, seconds after the barriers drop, and fast/mid/late.
SELECT game_id, map, round_num, team AS attacker, site, round(plant_s, 1) AS plant_s, plant_time, win_type
FROM team_rounds WHERE series_id = '2972913' AND side = 'attack' AND planted = 1
ORDER BY game_id, round_num;

-- 7. Plants per site per attacking team (what a site claim counts).
SELECT map, team, site, count(*) AS plants
FROM team_rounds WHERE series_id = '2972913' AND side = 'attack' AND planted = 1
GROUP BY map, team, site ORDER BY map, team, site;

-- 8. First kills: who got them and with what.
SELECT team, first_kill_weapon, count(*) AS rounds
FROM team_rounds WHERE series_id = '2972913' AND first_kill = 1
GROUP BY team, first_kill_weapon ORDER BY team, rounds DESC;

-- 9. Every first kill has exactly one team with first_kill and the other with first_death.
SELECT game_id, round_num, sum(first_kill) AS fk, sum(first_death) AS fd
FROM team_rounds WHERE series_id = '2972913'
GROUP BY game_id, round_num HAVING fk <> fd OR fk > 1;  -- expect no rows

-- 10. Weapons held at the end of the buy phase (rounds where anyone on the team had an Operator).
SELECT team, sum(instr(weapons, ',operator,') > 0) AS rounds_with_operator, count(*) AS rounds
FROM team_rounds WHERE series_id = '2972913' GROUP BY team;

-- 11. Raw kills: weapon, first kill, killer side and positions for one round.
SELECT k.round_num, k.idx, round(k.t_s, 1) AS t_s, k.killer_side, k.weapon, k.first_kill,
       round(k.kx) AS kx, round(k.ky) AS ky, round(k.vx) AS vx, round(k.vy) AS vy
FROM kills k JOIN games g ON g.game_id = k.game_id
WHERE k.series_id = '2972913' AND k.round_num = 1 AND g.game_number = 1 ORDER BY k.idx;

-- 12. Rules in force when the tables were built, and maps left out or renumbered.
SELECT key, value FROM store_meta;

-- 13. Pool records for the teams in the series, across their leagues and maps.
SELECT team, league, map, games, maps_won, maps_lost, winning
FROM team_pool WHERE team IN (SELECT DISTINCT team FROM team_maps WHERE series_id = '2972913')
ORDER BY team, league, map;
