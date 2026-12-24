-- Prove It: They go B after winning the pistol on attack.
-- Data source: local_data/rounds.sqlite (SQLite). Change the team to compare.

-- The verdict: x of n
SELECT sum(hit != 0) AS x, count(*) AS n
FROM (
SELECT *, site = 'B' AS hit
FROM team_rounds
WHERE side = 'attack'
  AND round_type = 'post-pistol'
  AND pistol_won = 1
  AND planted = 1
) WHERE team = 'G2 Esports';

-- The league base rate
SELECT league, sum(hit != 0) AS x, count(*) AS n
FROM (
SELECT *, site = 'B' AS hit
FROM team_rounds
WHERE side = 'attack'
  AND round_type = 'post-pistol'
  AND pistol_won = 1
  AND planted = 1
)
WHERE league IN (SELECT DISTINCT league FROM team_rounds WHERE team = 'G2 Esports')
GROUP BY league;

-- The counted rounds
SELECT series_id, map, round_num, site, buy, won, hit
FROM (
SELECT *, site = 'B' AS hit
FROM team_rounds
WHERE side = 'attack'
  AND round_type = 'post-pistol'
  AND pistol_won = 1
  AND planted = 1
) WHERE team = 'G2 Esports'
ORDER BY played_on, series_id, game_id;
