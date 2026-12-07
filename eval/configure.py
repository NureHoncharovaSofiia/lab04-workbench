"""Перенесення налаштувань ЛР 2 до локального .env без друку ключа."""
import argparse
from pathlib import Path

from dotenv import dotenv_values


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous_env", type=Path)
    parser.add_argument("--vault", type=Path)
    parser.add_argument("--model", default="gemini-3.1-flash-lite")
    args = parser.parse_args()
    source = args.previous_env.expanduser().resolve()
    if not source.is_file():
        parser.error("Файл налаштувань ЛР 2 не знайдено.")
    values = dotenv_values(source)
    if not values.get("GEMINI_API_KEY"):
        parser.error("У попередньому .env відсутній GEMINI_API_KEY.")
    if not args.vault and not values.get("OBSIDIAN_VAULT"):
        parser.error("Потрібно вказати шлях до сховища через --vault.")
    vault = (args.vault or source.parent / values["OBSIDIAN_VAULT"]).expanduser().resolve()
    if not vault.is_dir():
        parser.error("Папка сховища не знайдена. Перевірте --vault.")
    index = (source.parent / (values.get("CHROMA_PATH") or "chroma_data")).resolve()
    values.update(OBSIDIAN_VAULT=str(vault), OBSIDIAN_VAULT_NAME=vault.name,
                  GEMINI_MODEL=args.model, CHROMA_PATH=str(
                      index if (index / "chroma.sqlite3").exists() else Path("chroma_data").resolve()))
    target = Path(".env")
    try:
        with target.open("x", encoding="utf-8") as file:
            target.chmod(0o600)
            for name, value in values.items():
                if (name not in {"GEMINI_API_KEY", "GEMINI_MODEL", "OBSIDIAN_VAULT",
                                "OBSIDIAN_VAULT_NAME", "CHROMA_PATH", "EMBED_MODEL", "EMBED_DIM"}
                        and not name.startswith("KB_")):
                    continue
                if value is not None:
                    escaped = value.replace("\\", "\\\\").replace("'", "\\'")
                    file.write(f"{name}='{escaped}'\n")
    except FileExistsError:
        parser.error("Локальний .env вже існує. Використайте чинні налаштування або змініть файл вручну.")
    print("Створено локальний .env.")
    if not (index / "chroma.sqlite3").exists():
        print("Індекс відсутній. Виконайте uv run python -m kb.indexer.")


if __name__ == "__main__":
    main()
