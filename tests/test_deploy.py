"""The upload check passes the builder's site and stops anything beyond the cards and their strip tiles."""
import json

import pytest

import synth
from proveit import app as app_mod
from proveit import deploy, engine, static

DOC = "# Alpha\n- They go B on attack.\n- They are strong on Haven.\n- They lurk a lot\n- Their Sova recons early on attack."


@pytest.fixture
def site(tmp_path_factory, monkeypatch, tmp_path):
    store = synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    data = static.payload(DOC, "# Alpha\n- They go A on attack.")
    data["timer"] = "Checked 3 claims in 40 ms · proof run 2026-12-07T14:40:25+00:00"
    return static.build(tmp_path / "site", data,
                        {"run_at": "2026-12-07T14:40:25+00:00", "labels_committed": "2026-12-01"})


def _edit_data(site, change):
    path = site / "static" / "data.js"
    data = deploy._load_js(path, "PROVEIT_STATIC")
    change(data)
    path.write_text("window.PROVEIT_STATIC = " + json.dumps(data) + ";\n", encoding="utf-8")


def test_the_builders_site_passes(site):
    assert deploy.check_site(site) == []


def test_an_extra_file_or_a_missing_one_stops_it(site, tmp_path):
    (site / "static" / "rounds.json").write_text("[]", encoding="utf-8")
    (site / "eval.html").unlink()
    problems = deploy.check_site(site)
    assert len(problems) == 1 and "extra ['static/rounds.json']" in problems[0] and "eval.html" in problems[0]
    assert deploy.check_site(tmp_path / "nowhere")[0].endswith("run python -m proveit.static first")


def test_a_round_id_a_date_or_a_position_in_the_data_stops_it(site):
    def leak(data):
        data["cards"][0]["rounds"][0]["series_id"] = 2972913
        data["cards"][0]["rounds"][0]["played_on"] = "2025-03-01"
        data["cards"][1]["points"] = [[1, 2]]

    _edit_data(site, leak)
    text = "\n".join(deploy.check_site(site))
    for what in ("strip tile carries", "keys the builder does not keep", "contains series_id", "contains played_on",
                 '"points"', "7+ digit id", "a date"):
        assert what in text


def test_a_cards_sql_may_name_columns_and_its_chart_passes_but_ids_elsewhere_do_not(site):
    data = deploy._load_js(site / "static" / "data.js", "PROVEIT_STATIC")
    recon = data["cards"][-1]
    assert "game_id" in recon["sql"] and recon["chart"]["svg"].startswith("<svg")
    assert deploy.check_site(site) == []
    _edit_data(site, lambda d: d["cards"][-1]["chart"].update(note="game_id 7"))
    assert any("contains game_id" in p for p in deploy.check_site(site))


def test_the_recent_window_start_and_the_timer_are_the_only_dates_allowed(site):
    def recent(data):
        data["cards"][0]["recent"] = {"since": "2025-06-02", "x": 1, "n": 2, "stamp": "TOO FEW ROUNDS"}

    _edit_data(site, recent)
    assert deploy.check_site(site) == []
    _edit_data(site, lambda d: d["cards"][0].update(line="Seen on 2025-06-09"))
    assert any("a date" in p for p in deploy.check_site(site))


@pytest.mark.parametrize("leak", ["C:\\Users\\someone\\local_data", "token = 'abcdefghijk123'",
                                  "sk-ant-api03-abcdefghijklmnopqrstuv", "someone@example.com"])
def test_paths_keys_and_emails_stop_it_in_any_file(site, leak):
    js = site / "static" / "app.js"
    js.write_text(js.read_text(encoding="utf-8") + f"\n// {leak}\n", encoding="utf-8")
    assert deploy.check_site(site)


def test_cards_must_still_equal_the_proof_run(site):
    cards = deploy._load_js(site / "static" / "data.js", "PROVEIT_STATIC")["cards"]
    proof = {"cards": [{"id": c["id"], "line": c["line"], "stamp": c["stamp"], "x": c.get("x"), "n": c.get("n"),
                        "base_x": c.get("base_x"), "base_n": c.get("base_n"),
                        "chart": c["chart"] and {k: c["chart"][k] for k in ("map", "held", "rounds")}
                        if "chart" in c else None,
                        "counted": [{"map": r["map"], "round": r.get("round_num"), "hit": bool(r["hit"])}
                                    for r in c.get("rounds", [])]} for c in cards]}
    assert deploy.check_site(site, proof) == []
    proof["cards"][0]["x"] += 1
    assert deploy.check_site(site, proof) == [f"{cards[0]['id']}: x {cards[0]['x']!r} here, "
                                              f"{proof['cards'][0]['x']!r} in the proof run"]


def test_staging_adds_noindex_and_keeps_the_project_link(site, tmp_path):
    dest = tmp_path / "prove-it"
    (dest / ".vercel").mkdir(parents=True)
    (dest / ".vercel" / "project.json").write_text("{}", encoding="utf-8")
    (dest / "old.html").write_text("x", encoding="utf-8")
    deploy.stage(site, dest)
    names = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert names == sorted(deploy.FILES + ["vercel.json", ".vercel/project.json"])
    headers = json.loads((dest / "vercel.json").read_text(encoding="utf-8"))["headers"][0]["headers"]
    assert {"key": "X-Robots-Tag", "value": "noindex, nofollow"} in headers


def test_urls_are_read_with_or_without_the_scheme():
    out = ('{"message": "Deployment prove-bsr9jxyvx-team.vercel.app ready."}\n'
           "  Aliases\n    https://prove-it-brown.vercel.app\n    https://prove-bsr9jxyvx-team.vercel.app")
    assert deploy._urls(out) == ["https://prove-bsr9jxyvx-team.vercel.app", "https://prove-it-brown.vercel.app"]


def test_live_staging_proxies_the_api_under_the_prefix_only_in_the_staged_file(site, tmp_path):
    dest = deploy.stage(site, tmp_path / "prove-it", live="https://tunnel.example:10000/", prefix="k3y")
    cfg = json.loads((dest / "vercel.json").read_text(encoding="utf-8"))
    assert cfg["rewrites"] == [{"source": "/api/:path*", "destination": "https://tunnel.example:10000/k3y/api/:path*"}]
    assert {"key": "X-Robots-Tag", "value": "noindex, nofollow"} in cfg["headers"][0]["headers"]
    assert not any("tunnel.example" in (dest / f).read_text(encoding="utf-8") for f in deploy.FILES)
    assert "rewrites" not in deploy.vercel_json()
