"""The second act: the model gets the prompt and nothing else, the report is frozen once, then stamped as written."""
import json

import pytest
from fastapi.testclient import TestClient

import synth
from proveit import app as app_mod
from proveit import engine, second_act

PROMPT = "Write a scouting report on the team Alpha.\n"
REPORT = "# Alpha\n- They go B on attack.\n- Their fakes are good.\n"


@pytest.fixture(scope="module")
def store(tmp_path_factory):
    return synth.build(tmp_path_factory.mktemp("store") / "rounds.sqlite")


@pytest.fixture
def act(tmp_path, monkeypatch):
    d = tmp_path / "eval" / "second_act"
    d.mkdir(parents=True)
    (d / "prompt.txt").write_text(PROMPT, encoding="utf-8")
    monkeypatch.setattr(second_act, "ROOT", tmp_path)
    monkeypatch.setattr(second_act, "ACT_DIR", d)
    monkeypatch.setattr(second_act, "PROMPT", d / "prompt.txt")
    monkeypatch.setattr(second_act, "REPORT", d / "report.json")
    return d


@pytest.fixture
def client(store, tmp_path, monkeypatch):
    connect = engine.connect
    monkeypatch.setattr(engine, "connect", lambda path=store: connect(path))
    monkeypatch.setattr(app_mod, "DB_PATH", store)
    monkeypatch.setattr(app_mod, "_NAMES", None)
    monkeypatch.setattr(app_mod, "RUNS_DIR", tmp_path / "runs")
    monkeypatch.setattr(app_mod, "find_datagrip", lambda: None)
    return TestClient(app_mod.app)


class Reply:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


ENV = {"PROVEIT_LLM_URL": "http://localhost:11434/v1/", "PROVEIT_LLM_MODEL": "some-local-model"}


def test_the_model_is_sent_the_prompt_and_nothing_else(act):
    sent = []

    def post(url, **kw):
        sent.append((url, kw))
        return Reply({"model": "some-local-model:7b", "choices": [{"message": {"content": REPORT}}]})

    rep = second_act.generate(ENV, post=post)
    [(url, kw)] = sent
    assert url == "http://localhost:11434/v1/chat/completions"
    assert kw["json"] == {"model": "some-local-model", "messages": [{"role": "user", "content": PROMPT}]}
    assert kw["headers"] == {}  # no key named, none sent
    assert rep["model"] == "some-local-model:7b" and rep["report"] == REPORT
    on_disk = json.loads((act / "report.json").read_text(encoding="utf-8"))
    assert on_disk == rep and on_disk["prompt_file"] == "eval/second_act/prompt.txt"


def test_a_key_goes_in_the_header_only_when_named(act):
    sent = []
    second_act.generate({**ENV, "PROVEIT_LLM_KEY": "k"},
                        post=lambda url, **kw: sent.append(kw) or Reply({"choices": [{"message": {"content": "x"}}]}))
    assert sent[0]["headers"] == {"Authorization": "Bearer k"}


def test_generate_needs_an_endpoint_and_never_remakes_a_report(act):
    never = lambda *a, **kw: pytest.fail("no call should be made")  # noqa: E731
    with pytest.raises(second_act.ActError, match="PROVEIT_LLM_URL"):
        second_act.generate({}, post=never)
    second_act.freeze(REPORT, "m", "2026-12-08", "test")
    with pytest.raises(second_act.ActError, match="never remade"):
        second_act.generate(ENV, post=never)
    with pytest.raises(second_act.ActError, match="never remade"):
        second_act.freeze("other", "m", "2026-12-08", "test")
    assert second_act.frozen()["report"] == REPORT


def test_the_frozen_report_is_stamped_line_by_line_as_written(act, client):
    second_act.freeze(REPORT, "m", "2026-12-08", "test")
    out = second_act.check(client)
    assert [c["line"] for c in out["cards"]] == ["They go B on attack.", "Their fakes are good."]
    assert [c["stamp"] for c in out["cards"]] == ["TRUE BUT NOT A TELL", "CAN'T OBSERVE"]
    assert out["stamps"] == {"TRUE BUT NOT A TELL": 1, "CAN'T OBSERVE": 1}
    assert (out["model"], out["generated_on"]) == ("m", "2026-12-08")
    assert all("rounds" not in c for c in out["cards"])  # counts and references only, as in demo.json


def test_check_refuses_with_no_report_or_a_changed_prompt(act, client):
    with pytest.raises(second_act.ActError, match="No frozen report yet"):
        second_act.check(client)
    second_act.freeze(REPORT, "m", "2026-12-08", "test")
    (act / "prompt.txt").write_text(PROMPT + "Be brief.\n", encoding="utf-8")
    assert second_act.frozen() is None
    with pytest.raises(second_act.ActError, match="prompt.txt changed"):
        second_act.check(client)


def test_the_cli_says_when_there_is_nothing_to_stamp(act, capsys):
    assert second_act.main([]) == 2
    assert "No frozen report yet" in capsys.readouterr().err


def test_the_sheet_offers_the_report_only_once_one_is_frozen(act, client):
    assert client.get("/api/second-act").json() == {"available": False}
    second_act.freeze(REPORT, "m", "2026-12-08", "test")
    a = client.get("/api/second-act").json()
    assert a == {"available": True, "model": "m", "generated_on": "2026-12-08", "report": REPORT,
                 "prompt_file": "eval/second_act/prompt.txt"}
