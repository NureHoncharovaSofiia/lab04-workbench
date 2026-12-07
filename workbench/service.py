import asyncio
import re
import time
from pathlib import PurePosixPath
from urllib.parse import urlencode
from uuid import uuid4

from app.agent import build_workflow
from app.kb_assistant import build_assistant
from kb.vault import resolve_note_path
from run_cli import run_once

from .exporters import markdown, sarif


class Workbench:
    def __init__(self, tools, team_model, assistant_model, journal, vault_name, mode):
        self.tools = tools
        self.team_model = team_model
        self.assistant_model = assistant_model
        self.journal = journal
        self.vault_name = vault_name
        self.mode = mode

    def _run(self, agent, request, kind, model, on_event=None):
        started = time.perf_counter()
        try:
            result = asyncio.run(run_once(agent, request, on_event))
        except Exception:
            self.journal.add(kind, self.mode, model.model, time.perf_counter() - started,
                             0, 0, "error")
            raise RuntimeError("Помилка запуску. Перевірте конфігурацію, індекс і квоту API.") from None
        reason = result["state"].get("stop_reason", "answered")
        result["id"] = self.journal.add(
            kind, self.mode, model.model, result["seconds"], sum(result["llm_calls"].values()),
            sum(result["tokens"].values()), reason)
        return result

    def ask(self, question):
        question = question.strip()
        if not 1 <= len(question) <= 1500:
            raise ValueError("Введіть питання до 1500 символів.")
        run = self._run(build_assistant(self.assistant_model, self.tools), question,
                        "kb", self.assistant_model)
        paths = {}
        for result in run["tool_results"]:
            for source, path in re.findall(r'<(?:fragment|note) source="([^"]+)" path="([^"]+)"',
                                           str(result.get("result", ""))):
                try:
                    resolve_note_path(self.tools.vault, path)
                except (ValueError, FileNotFoundError):
                    continue
                paths.setdefault(path, {"title": source.strip("[]"), "path": path,
                                      "url": "obsidian://open?" + urlencode(
                                          {"vault": self.vault_name, "file": path})})
        answer = next((e["text"] for e in reversed(run["trace"])
                       if e["author"] == "kb_assistant" and e["text"]), "")
        run["answer"] = answer if paths else "У базі знань не знайдено джерел для відповіді."
        run["sources"] = list(paths.values())
        return run

    def run_team(self, source, filename="snippet.py", on_event=None):
        if not re.fullmatch(r"[\w .-]+\.py", filename) or len(filename) > 140:
            raise ValueError("Укажіть коректну назву файла .py.")
        run = self._run(build_workflow(self.team_model, self.tools.search_knowledge),
                        source, "team", self.team_model, on_event)
        state = run["state"]
        run["markdown"] = markdown(state, filename)
        run["sarif"] = None
        if state["stop_reason"] in {"approved", "max_drafts"} and state.get("verdict"):
            run["sarif"] = sarif(state["review"], filename)
        return run

    def save_review(self, run, reviewer, confirmed):
        reviewer = reviewer.strip()
        if not confirmed or not reviewer or len(reviewer) > 120 or len(reviewer.splitlines()) != 1:
            raise ValueError("Підтвердьте перевірку та вкажіть ім’я рецензента.")
        if not run.get("sarif"):
            raise ValueError("Для збереження потрібен структурований результат із висновком рецензента.")
        inbox = self.tools.vault / "Inbox"
        inbox.mkdir(exist_ok=True)
        if inbox.is_symlink() or not inbox.resolve().is_relative_to(self.tools.vault.resolve()):
            raise ValueError("Папка Inbox має бути всередині сховища.")
        path = inbox / f"review-{run['id']}-{uuid4().hex[:8]}.md"
        with path.open("x", encoding="utf-8") as file:
            file.write(f"{run['markdown']}\nПогодив(-ла): {reviewer}\n")
        relative = PurePosixPath(path.relative_to(self.tools.vault)).as_posix()
        self.journal.saved(run["id"], relative)
        return relative

    def rate(self, run_id, rating):
        self.journal.rate(run_id, rating)

    def history(self):
        return self.journal.history()

    def export_history(self):
        return self.journal.csv()
