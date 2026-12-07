"""Запуск 10 сценаріїв Gemini з відновленням після переривання."""
import argparse
import json
import time
from pathlib import Path

from workbench.setup import live_service

QUESTIONS = (
    "Які ознаки якісної вимоги за ISO 29148?",
    "Як оформити критерії приймання?",
    "Як працює трасованість вимог?",
    "Як описати вимоги до продуктивності?",
    "Чим use case відрізняється від user story?",
    "Як описати зручність використання?",
    "Як керувати змінами вимог?",
    "Які обмеження варто фіксувати у специфікації вимог?",
)
REVIEWS = (
    "def mean(values):\n    return sum(values) / len(values)",
    "def collect(item, items=[]):\n    items.append(item)\n    return items",
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pause", type=float, default=65)
    args = parser.parse_args()
    service = live_service()
    output = Path("runs/live")
    output.mkdir(parents=True, exist_ok=True)
    cases = [("kb", question) for question in QUESTIONS] + [("team", code) for code in REVIEWS]
    for i, (kind, request) in enumerate(cases, 1):
        trace = output / f"{i:02d}-{kind}.json"
        if trace.exists():
            continue
        print(f"Сценарій {i}/10 ({kind})", flush=True)
        for attempt in range(2):
            try:
                result = service.ask(request) if kind == "kb" else service.run_team(request)
                break
            except RuntimeError:
                if attempt:
                    raise
                print("Запуск перервано. Повтор через паузу.", flush=True)
                time.sleep(args.pause)
        temp = trace.with_suffix(".tmp")
        temp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        temp.replace(trace)
        (output / "workbench-runs.csv").write_text(service.export_history(), encoding="utf-8-sig")
        if i < len(cases):
            time.sleep(args.pause)


if __name__ == "__main__":
    main()
