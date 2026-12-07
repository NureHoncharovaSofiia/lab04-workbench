import os
from pathlib import Path

import streamlit as st

from workbench.setup import DEMO_CODE, demo_service, live_service


@st.cache_resource
def get_service(demo):
    if demo:
        return demo_service(Path("demo_vault").resolve(), Path("workbench-demo.db"))
    return live_service()


def app():
    st.set_page_config(page_title="Робоче місце розробника", layout="wide")
    st.title("Робоче місце розробника")
    st.caption("ЛР № 4 · Конструювання ПЗ · Рев’ю коду Python")
    demo = os.getenv("WORKBENCH_DEMO") == "1"
    if demo:
        st.info("Демонстраційний режим. Для рев’ю використайте заповнений приклад mean.")
    try:
        service = st.session_state.get("service") or get_service(demo)
    except (ValueError, RuntimeError) as exc:
        st.warning(str(exc))
        return

    kb, team, history = st.tabs(["База знань", "Команда агентів", "Історія і метрики"])
    with kb:
        chat(service)
    with team:
        review(service, demo)
    with history:
        show_history(service)


def chat(service):
    st.subheader("Питання до бази знань")
    if "chat" not in st.session_state:
        st.session_state.chat = []
    with st.form("chat_form", clear_on_submit=True):
        question = st.text_input("Запит до бази знань", max_chars=1500)
        send = st.form_submit_button("Запитати")
    if send:
        try:
            result = service.ask(question)
            st.session_state.chat.append((question, result))
        except (RuntimeError, ValueError) as exc:
            st.error(str(exc))
    for question, result in st.session_state.chat:
        with st.chat_message("user"):
            st.text(question)
        with st.chat_message("assistant"):
            st.markdown(result["answer"])
            for source in result["sources"]:
                st.link_button(f"Відкрити в Obsidian · {source['title']}", source["url"])
                st.caption(source["path"])


def review(service, demo):
    st.subheader("Рев’ю коду Python")
    limit = int(os.getenv("MAX_TEAM_RUNS", "10"))
    count = st.session_state.get("team_count", 0)
    st.caption(f"Запуски команди в сесії: {count} із {limit}")
    with st.form("review_form"):
        upload = st.file_uploader("Файл Python (.py)", type=["py"], disabled=demo)
        code = st.text_area("Код Python", DEMO_CODE if demo else "", max_chars=4000, height=140)
        start = st.form_submit_button("Запустити рев’ю", disabled=count >= limit)
    if start:
        try:
            if upload and upload.size > 16000:
                raise ValueError("Файл має містити до 4000 символів.")
            source = upload.getvalue().decode("utf-8-sig") if upload else code
            if demo and source.strip() != DEMO_CODE:
                raise ValueError("Для демонстраційного рев’ю використайте приклад mean.")
            st.session_state.team_count = count + 1
            st.session_state.pop("last_review", None)
            with st.status("Команда працює…") as status:
                result = service.run_team(source, upload.name if upload else "snippet.py",
                                          on_event=lambda event: st.write(event["node"]))
                status.update(label="Команда завершила роботу", state="complete")
            st.session_state.last_review = result
            if count + 1 >= limit:
                st.rerun()
        except (RuntimeError, ValueError) as exc:
            st.error(str(exc))
    result = st.session_state.get("last_review")
    if not result:
        return
    st.markdown(result["markdown"])
    metrics = st.columns(3)
    for col, label, value in zip(metrics, ("Час, с", "Виклики моделі", "Токени"),
                                 (result["seconds"], sum(result["llm_calls"].values()),
                                  sum(result["tokens"].values()))):
        col.metric(label, value)
    with st.expander("Хід роботи"):
        st.table([{"Вузол": e["node"], "Час, с": e["t"], "Перехід": e["route"]}
                  for e in result["trace"] if e["node"]])
    st.download_button("Завантажити Markdown", result["markdown"], "review.md", "text/markdown")
    if result["sarif"] is None:
        return
    st.download_button("Завантажити SARIF", result["sarif"], "review.sarif.json", "application/json")
    run_id = result["id"]
    reviewer = st.text_input("Ім’я рецензента", max_chars=120, key=f"name-{run_id}")
    confirmed = st.checkbox("Перевірено людиною. Погоджую збереження в Inbox.", key=f"ack-{run_id}")
    if st.button("Зберегти в Inbox", disabled=not (reviewer.strip() and confirmed)):
        try:
            st.session_state[f"saved-{run_id}"] = service.save_review(result, reviewer, confirmed)
        except (OSError, ValueError) as exc:
            st.error(str(exc))
    if path := st.session_state.get(f"saved-{run_id}"):
        st.success(f"Збережено {path}")


def show_history(service):
    st.subheader("Журнал запусків")
    rows = service.history()
    if not rows:
        st.info("Запустіть рев’ю або поставте запитання до бази знань.")
        return
    run_id = st.selectbox("Номер запуску для оцінки", [row["id"] for row in rows])
    positive, negative = st.columns(2)
    if positive.button("Корисно"):
        service.rate(run_id, 1)
    if negative.button("Некорисно"):
        service.rate(run_id, 0)
    rows = service.history()
    rated = [row["rating"] for row in rows if row["rating"] is not None]
    columns = st.columns(3)
    columns[0].metric("Запуски", len(rows))
    columns[1].metric("Середній час, с", f"{sum(row['seconds'] for row in rows)/len(rows):.2f}")
    columns[2].metric("Позитивні оцінки", f"{sum(rated)/len(rated):.0%}" if rated else "—")
    st.dataframe(rows, hide_index=True)
    st.download_button("Завантажити журнал CSV", service.export_history(),
                       "workbench-runs.csv", "text/csv")


app()
