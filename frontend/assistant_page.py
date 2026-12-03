"""Candidate-only, local scripted job-safety assistant."""

import streamlit as st

import assistant
from frontend.i18n import current_language, t
from frontend.ui import render_header
from utils import auth_service

HISTORY_KEY = "chat_history"


def _ask(question, user_id, db_path):
    question = (question or "").strip()
    if question:
        language = current_language()
        response = assistant.reply(question, language, st.session_state.get("latest_analysis"), t)
        try:
            auth_service.record_chat_exchange(user_id, question, response, db_path)
            st.session_state[HISTORY_KEY] = auth_service.get_user_chat_history(user_id, db_path)
            st.session_state.pop("chat_storage_error", None)
        except auth_service.DatabaseError:
            st.session_state["chat_storage_error"] = "Your question could not be saved. Please try again."


def _submit(user_id, db_path):
    _ask(st.session_state.get("chat_input"), user_id, db_path)


def _clear(user_id, db_path):
    try:
        auth_service.clear_user_chat_history(user_id, db_path)
    except auth_service.DatabaseError:
        st.session_state["chat_storage_error"] = "Saved chat history could not be cleared. Please try again."
        return
    st.session_state.pop(HISTORY_KEY, None)
    st.session_state.pop("chat_input", None)
    st.session_state.pop("chat_storage_error", None)


def assistant_page(user, db_path):
    render_header("ScamLens_AI / Assistant", t("Safety assistant"), t("Scripted job-safety help in English and Hindi"))
    st.info(t("This is a scripted helper, not a generative AI. It runs locally, covers a fixed set of topics, and never changes a model score. Do not type passwords, OTPs or bank details."))
    st.caption(t("Questions and scripted replies are saved privately to your account on this device. Use Clear chat to delete them."))
    try:
        history = auth_service.get_user_chat_history(user["id"], db_path)
    except auth_service.DatabaseError:
        st.error(t("Saved chat history could not be loaded."))
        return
    st.session_state[HISTORY_KEY] = history
    storage_error = st.session_state.pop("chat_storage_error", None)
    if storage_error:
        st.error(t(storage_error))
    language = current_language()
    with st.container(border=True):
        st.markdown(f"**{t('Suggested questions')}**")
        columns = st.columns(2)
        for index, topic in enumerate(assistant.SUGGESTED_TOPICS):
            question = assistant.QUESTIONS[language][topic]
            with columns[index % 2]:
                st.button(
                    question,
                    key=f"chat_topic_{topic}",
                    width="stretch",
                    on_click=_ask,
                    args=(question, user["id"], db_path),
                )

    with st.chat_message("assistant"):
        st.markdown(assistant.ANSWERS[language]["greeting"])
    for exchange in history:
        with st.chat_message("user"):
            st.text(exchange["message"])
        with st.chat_message("assistant"):
            st.markdown(exchange["response"])
    st.chat_input(
        t("Ask about a job offer"),
        key="chat_input",
        max_chars=500,
        on_submit=_submit,
        args=(user["id"], db_path),
    )
    if st.session_state.get(HISTORY_KEY):
        st.button(
            t("Clear chat"),
            icon=":material/delete:",
            key="chat_clear",
            on_click=_clear,
            args=(user["id"], db_path),
        )
