"""Import archives and rank the persistent MongoDB corpus through Neo4j."""
import streamlit as st

from ui.results_view import render_results
from ui.upload_view import render_upload


def main():
    st.set_page_config(page_title="Подбор кандидатов", page_icon="📄", layout="wide")
    if st.query_params.get("view") == "skills":
        from ui.skill_evaluation_view import render_skill_evaluation

        st.html('<a href="?">← К подбору кандидатов</a>')
        render_skill_evaluation()
        return

    st.title("Подбор кандидатов")
    render_upload()
    render_results()
    st.html("""
        <style>
            .st-key-skill_check_link a {
                color: inherit;
                opacity: 0.72;
            }
            .st-key-skill_check_link a p {
                font-size: 0.8rem;
            }
        </style>
    """)
    with st.container(key="skill_check_link", horizontal=True, horizontal_alignment="right"):
        st.link_button("Проверка навыков", "?view=skills", type="tertiary")


if __name__ == "__main__":
    main()
