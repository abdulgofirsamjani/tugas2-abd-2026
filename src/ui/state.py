"""Navigasi dan sinkronisasi kotak pencarian dengan filter bersama."""

import streamlit as st

PAGES = ("Beranda", "Ringkasan", "Analisis", "Eksplorasi", "Kualitas Data")
DEFAULTS = {
    "news_search": "",
    "search_field": "Judul",
    "date_mode": "Semua tanggal",
    "period_grain": "Bulanan",
    "keyword_source": "Judul",
    "row_limit": 100,
}


def initialize() -> None:
    state = st.session_state
    state.setdefault("page", PAGES[0])
    state.setdefault("article_page", 1)
    state.setdefault("analysis_view", "Tren")
    state.setdefault("include_undated", state.get("saved_undated", True))
    for key, value in DEFAULTS.items():
        state.setdefault(key, value)


def navigate(page: str) -> None:
    st.session_state.page = page


def select_source(revision: str) -> None:
    if st.session_state.get("source_revision") != revision:
        st.session_state.source_revision = revision
        st.session_state.pop("date_range", None)
        st.session_state.pop("saved_range", None)


def track_filters(filters) -> None:
    signature = (st.session_state.source_revision, filters.query, filters.page_size)
    if st.session_state.get("archive_filter") != signature:
        st.session_state.archive_filter = signature
        st.session_state.article_page = 1


def reset_filters() -> None:
    st.session_state.update(DEFAULTS)
    st.session_state.include_undated = True
    st.session_state.pop("saved_undated", None)
    st.session_state.article_page = 1
    st.session_state.pop("date_range", None)
    st.session_state.pop("saved_range", None)
    sync_search()


def save_undated() -> None:
    st.session_state.saved_undated = st.session_state.include_undated


def sync_search() -> None:
    for key in ("home_search", "archive_search"):
        st.session_state[key] = st.session_state.news_search


def search_from(key: str, target: str) -> None:
    st.session_state.news_search = st.session_state[key].strip()
    sync_search()
    navigate(target)


def search_word(word: str) -> None:
    st.session_state.news_search = word
    st.session_state.search_field = st.session_state.keyword_source
    sync_search()
    navigate("Eksplorasi")


def set_page_number(value: int) -> None:
    st.session_state.article_page = value


def update_page_number() -> None:
    set_page_number(st.session_state.explorer_page)
