"""Перевірка демонстрації в реальному браузері та збереження знімків."""
import argparse
from pathlib import Path

from playwright.sync_api import sync_playwright


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--url", default="http://localhost:8501")
    cli.add_argument("--chromium")
    cli.add_argument("--output", type=Path, default=Path("runs/e2e"))
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as manager:
        browser = manager.chromium.launch(executable_path=args.chromium)
        page = browser.new_page(viewport={"width": 1260, "height": 880})
        page.set_default_timeout(10000)
        page.goto(args.url)
        page.get_by_role("textbox", name="Запит до бази знань").fill("Що перевіряє рев’ю коду Python?")
        page.get_by_role("button", name="Запитати").click()
        page.get_by_role("link", name="Відкрити в Obsidian", exact=False).first.wait_for()
        page.screenshot(path=args.output / "kb.png", full_page=True)
        page.get_by_role("tab", name="Команда агентів").click()
        page.get_by_role("button", name="Запустити рев’ю").click()
        page.get_by_role("button", name="Завантажити SARIF").wait_for()
        save = page.get_by_role("button", name="Зберегти в Inbox")
        assert save.is_disabled()
        page.get_by_role("textbox", name="Ім’я рецензента").fill("Демо-рецензент")
        page.get_by_role("textbox", name="Ім’я рецензента").press("Enter")
        page.get_by_role("checkbox", name="Перевірено людиною", exact=False).press("Space")
        save.scroll_into_view_if_needed()
        save.click()
        page.get_by_text("Збережено Inbox/", exact=False).wait_for()
        page.screenshot(path=args.output / "team.png", full_page=True)
        page.get_by_role("tab", name="Історія і метрики").click()
        page.get_by_role("button", name="Завантажити журнал CSV").wait_for()
        page.screenshot(path=args.output / "history.png", full_page=True)
        browser.close()


if __name__ == "__main__":
    main()
