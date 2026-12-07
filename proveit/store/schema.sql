-- Prove It round store. Built from the GRID feeds into local_data/ (gitignored, never committed).

CREATE TABLE IF NOT EXISTS series (
    series_id       TEXT PRIMARY KEY,
    event           TEXT,
    stage           TEXT,
    league          TEXT,
    scheduled_start TEXT
);

CREATE TABLE IF NOT EXISTS games (
    game_id     TEXT PRIMARY KEY,
    series_id   TEXT,
    game_number INTEGER,
    map         TEXT,
    started_at  TEXT,
    session     INTEGER,
    valid       INTEGER,
    min_x REAL, min_y REAL, max_x REAL, max_y REAL
);

-- One row per played round (raw facts from the feed).
CREATE TABLE IF NOT EXISTS rounds (
    series_id      TEXT,
    game_id        TEXT,
    round_num      INTEGER,
    freeze_end_at  TEXT,
    atk_team_id    TEXT,
    def_team_id    TEXT,
    atk_loadout    INTEGER,
    def_loadout    INTEGER,
    atk_money      INTEGER,
    def_money      INTEGER,
    winner_team_id TEXT,
    win_type       TEXT,
    planted        INTEGER,
    plant_x        REAL,
    plant_y        REAL,
    plant_s        REAL,
    planter_id     TEXT,
    plant_site     TEXT,
    defused        INTEGER,
    exploded       INTEGER,
    fk_team_id     TEXT,
    fk_killer_id   TEXT,
    fk_victim_id   TEXT,
    fk_weapon      TEXT,
    fk_s           REAL,
    fk_x REAL, fk_y REAL, fv_x REAL, fv_y REAL,
    started_at     TEXT,  -- the buy phase began (game-started-round)
    ended_at       TEXT,  -- the round was won (team-won-round)
    PRIMARY KEY (game_id, round_num)
);

CREATE TABLE IF NOT EXISTS kills (
    series_id   TEXT,
    game_id     TEXT,
    round_num   INTEGER,
    idx         INTEGER,
    t_s         REAL,
    killer_id   TEXT,
    killer_team TEXT,
    killer_side TEXT,
    victim_id   TEXT,
    victim_team TEXT,
    weapon      TEXT,
    first_kill  INTEGER,
    kx REAL, ky REAL, vx REAL, vy REAL
);

-- One row per player per round, from the full state at the end of the buy phase.
CREATE TABLE IF NOT EXISTS round_players (
    game_id    TEXT,
    round_num  INTEGER,
    team_id    TEXT,
    player_id  TEXT,
    player     TEXT,
    agent      TEXT,
    loadout    INTEGER,
    money      INTEGER,
    weapons    TEXT
);

CREATE TABLE IF NOT EXISTS teams (
    team_id TEXT PRIMARY KEY,
    name    TEXT,
    other_names TEXT
);

-- Ability casts from the supplement (where the caster stood, not where it landed). round_num is GRID's, as in
-- round_players; t_s is seconds after the barriers dropped (negative in the buy phase).
CREATE TABLE IF NOT EXISTS casts (
    series_id TEXT,
    game_id   TEXT,
    round_num INTEGER,
    t_s       REAL,
    player_id TEXT,
    team_id   TEXT,
    side      TEXT,
    agent     TEXT,
    ability   TEXT,
    slot      TEXT,
    x REAL, y REAL,
    site      TEXT,     -- bomb site nearest to where the caster stood
    in_grid   INTEGER   -- 1 when GRID's own feed reports the cast
);

CREATE TABLE IF NOT EXISTS ingest_log (
    series_id TEXT PRIMARY KEY,
    status    TEXT,
    n_rounds  INTEGER,
    seconds   REAL,
    note      TEXT
);

CREATE TABLE IF NOT EXISTS cast_log (
    series_id TEXT PRIMARY KEY,
    n_casts   INTEGER,
    note      TEXT
);

CREATE INDEX IF NOT EXISTS ix_kills_round ON kills (game_id, round_num);
CREATE INDEX IF NOT EXISTS ix_rp_round ON round_players (game_id, round_num);
CREATE INDEX IF NOT EXISTS ix_casts_round ON casts (game_id, round_num);
