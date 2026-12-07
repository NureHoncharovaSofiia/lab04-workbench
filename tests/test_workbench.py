import csv
import io
import json
import shutil
from pathlib import Path

import chromadb
import pytest
from streamlit.testing.v1 import AppTest

from workbench.setup import DEMO_CODE, demo_service
from workbench.storage import Journal


@pytest.fixture
def service(tmp_path):
    chromadb.api.client.SharedSystemClient.clear_system_cache()
    vault = tmp_path / "vault"
    shutil.copytree("demo_vault", vault, ignore=shutil.ignore_patterns("Inbox"))
    return demo_service(vault, tmp_path / "runs.db")


@pytest.fixture
def ui(service):
    application = AppTest.from_file(Path("streamlit_app.py").resolve(), default_timeout=25)
    application.session_state["service"] = service
    return application.run()


def test_context_and_reviewer(service):
    run = service.run_team(DEMO_CODE)
    assert "<fragment" in run["state"]["kb_context"]
    assert run["state"]["verdict"]["decision"] == "APPROVE"
    assert any(e["author"] == "reviewer" for e in run["trace"])
    assert run["state"]["stop_reason"] == "approved"


def test_reject_invalid_python(service):
    run = service.run_team("def broken(")
    assert run["state"]["stop_reason"] == "rejected"
    assert run["sarif"] is None


def test_live_events(service):
    events = []
    service.run_team(DEMO_CODE, on_event=events.append)
    assert "retrieve_context" in {event["node"].split("@")[0] for event in events}
    assert "reviewer" in {event["node"].split("@")[0] for event in events}


def test_sources(service):
    run = service.ask("Що перевіряє рев’ю коду Python?")
    assert run["sources"][0]["path"] == "Якість.md"
    assert run["sources"][0]["url"].startswith("obsidian://open?vault=vault&file=")
    assert "супровід" in run["answer"]


def test_markdown(service):
    result = service.run_team(DEMO_CODE, "test.py")
    assert result["markdown"].startswith("# Рев’ю `test.py`")
    assert "Рядок 2" in result["markdown"]


def test_sarif(service):
    run = service.run_team(DEMO_CODE, "test file.py")
    payload = json.loads(run["sarif"])
    assert payload["version"] == "2.1.0"
    finding = payload["runs"][0]["results"][0]
    assert finding["level"] == "error"
    loc = finding["locations"][0]["physicalLocation"]
    assert loc["region"]["startLine"] == 2
    assert loc["artifactLocation"]["uri"] == "test%20file.py"


def test_human_approval_and_unique_files(service):
    run = service.run_team(DEMO_CODE)
    with pytest.raises(ValueError):
        service.save_review(run, "Рецензент", False)
    with pytest.raises(ValueError):
        service.save_review(run, "", True)
    assert not (service.tools.vault / "Inbox").exists()
    first = service.save_review(run, "Рецензент", True)
    second = service.save_review(run, "Рецензент", True)
    assert first != second
    assert "Рецензент" in (service.tools.vault / first).read_text()
    assert service.history()[0]["saved_path"] == second


def test_sqlite_rating(tmp_path):
    journal = Journal(tmp_path / "index.db")
    run_id = journal.add("kb", "demo", "fixture", 0.5, 2, 0, "answered")
    journal.rate(run_id, 1)
    rows = list(csv.DictReader(io.StringIO(journal.csv())))
    assert rows[0]["rating"] == "1"
    assert rows[0]["mode"] == "demo"


def test_tabs(ui):
    assert [tab.label for tab in ui.tabs] == ["База знань", "Команда агентів", "Історія і метрики"]


def test_chat_retained(ui):
    ui.text_input[0].input("Що перевіряє рев’ю коду Python?")
    ui.button[0].click().run()
    assert any("obsidian://" in m.proto.url for m in ui.get("link_button"))
    ui.run()
    assert len(ui.chat_message) == 2


def test_team_and_human_ui(ui):
    ui.text_area[0].input(DEMO_CODE)
    ui.button[1].click().run()
    assert not ui.exception
    assert any("Хід роботи" == e.label for e in ui.expander)
    save = next(button for button in ui.button if button.label == "Зберегти в Inbox")
    assert save.disabled
    ui.text_input[1].input("Рецензент")
    ui.checkbox[0].check().run()
    save = next(button for button in ui.button if button.label == "Зберегти в Inbox")
    assert not save.disabled
    save.click().run()
    assert "Збережено Inbox/" in ui.success[0].value


def test_missing_configuration(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("WORKBENCH_DEMO", "0")
    ui = AppTest.from_file(Path("streamlit_app.py").resolve()).run()
    assert "GEMINI_API_KEY" in ui.warning[0].value


def test_session_cap(ui, monkeypatch):
    monkeypatch.setenv("MAX_TEAM_RUNS", "1")
    ui.text_area[0].input(DEMO_CODE)
    ui.button[1].click().run()
    assert ui.button[1].disabled
