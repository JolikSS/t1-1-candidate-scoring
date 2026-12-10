"""Таблица кандидатов по результату расчёта из st.session_state["run"]."""
import streamlit as st

from ui import api_client


def _select_candidate(table_key):
    cells = st.session_state[table_key]["selection"]["cells"]
    if cells and cells[0][1] == "Кандидат":
        run = st.session_state["run"]
        run["selected_candidate_row"] = cells[0][0]
        # Clear the selection as the dialog opens so the same cell can be clicked again.
        run["table_revision"] = run.get("table_revision", 0) + 1


@st.dialog("Резюме", width="medium")
def _show_resume(candidate):
    st.subheader(candidate["candidate"])
    resume_id = candidate.get("resume_id")
    if not resume_id:
        st.info("В этом расчёте нет ссылки на резюме.")
        return

    with st.spinner("Загружаю резюме…"):
        text = api_client.get_resume_text(resume_id)
    if text is None:
        return
    if not text.strip():
        st.info("Текст резюме отсутствует.")
        return
    with st.container(height=420 if len(text) > 1000 else "content", border=False):
        st.text(text, width="stretch")


def render_results():
    run = st.session_state.get("run")
    if run is None:
        return
    payload = run["payload"]
    candidates = payload["results"]
    st.subheader(f"Кандидаты: {payload['vacancy_title']}")
    table = [{"№": index, "Кандидат": row["candidate"],
              "Покрытие навыков, %": row["score"], "TF-IDF, сходство (0–100)": row["text_similarity"],
              "Совпало": ", ".join(row["matched_skills"]) or "—",
              "Не найдено": ", ".join(row["missing_skills"]) or "—"}
             for index, row in enumerate(candidates, 1)]
    st.caption("Порядок: покрытие обязательных навыков, затем сходство TF-IDF. "
               "Сходство не является вероятностью пригодности кандидата.")
    st.caption("Нажмите на имя в столбце «Кандидат», чтобы открыть резюме.")
    table_key = f"candidate_results_{payload['run_id']}_{run.get('table_revision', 0)}"
    st.dataframe(
        table,
        hide_index=True,
        key=table_key,
        on_select=lambda: _select_candidate(table_key),
        selection_mode="single-cell",
    )
    selected_row = run.pop("selected_candidate_row", None)
    if selected_row is not None:
        _show_resume(candidates[selected_row])
    api_client.show_errors(payload.get("errors", []))
