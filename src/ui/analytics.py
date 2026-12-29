"""Analisis per segmen. Hanya segmen pilihan yang menjalankan kueri."""

import streamlit as st

from src.news_analytics import KEYWORD_SAMPLE_LIMIT

from . import charts, data, forecasting, state
from .formatting import number, scope


def word_list(frame, source: str, *, global_snapshot: bool = False) -> None:
    if global_snapshot:
        st.caption(
            f"Peringkat {source.lower()} berasal dari agregat global offline pada sampel hingga "
            f"{number(KEYWORD_SAMPLE_LIMIT)} artikel. Filter tanggal dan kata kunci dashboard "
            "tidak mengubah peringkat ini. Snapshot ringan tidak menyimpan kolom text; "
            "pencarian isi berita tidak tersedia."
        )
    else:
        st.caption(f"Frekuensi pada {source.lower()} dari sampel hingga "
                   f"{number(KEYWORD_SAMPLE_LIMIT)} artikel terfilter. "
                   "Pilih kata untuk menelusuri arsip.")
    if frame.is_empty():
        return
    maximum = frame["frequency"].max()
    with st.container(key="words", horizontal=True, gap=None):
        for i, (word, frequency) in enumerate(frame.iter_rows()):
            scale = 1 if frequency >= maximum*.7 else 2 if frequency >= maximum*.35 else 3
            st.button(word, key=f"word_{scale}_{i}", help=f"{number(frequency)} kemunculan",
                      disabled=global_snapshot and source == "Isi berita",
                      on_click=state.search_word, args=(word,))


def get_words(dataset, filters):
    field = "title" if filters.keyword_source == "Judul" else "text"
    return data.keywords(dataset, source_field=field, **filters.query)


def select_view() -> None:
    st.session_state.analysis_view = st.session_state.analysis_segment


def render(dataset, filters) -> None:
    st.title("Analisis")
    st.caption(scope(filters))
    selected = st.segmented_control(
        "Jenis analisis", ["Tren", "Distribusi teks", "Kata populer", "Sumber", "Forecasting"],
        default=st.session_state.analysis_view, key="analysis_segment", required=True,
        on_change=select_view, label_visibility="collapsed",
    )
    with st.spinner("Menganalisis artikel…"):
        if selected == "Tren":
            frame = data.trend(dataset, interval=filters.interval, **filters.query)
            with st.container(key="night"):
                charts.trend(frame, filters.interval)
        elif selected == "Distribusi teks":
            with st.container(key="night"):
                charts.distribution(data.lengths(dataset, **filters.query))
        elif selected == "Kata populer":
            frame = get_words(dataset, filters)
            with st.container(key="night"):
                words, ranking = st.columns([5, 7], gap="medium")
                with words:
                    word_list(frame, filters.keyword_source, global_snapshot=dataset.dashboard)
                with ranking:
                    charts.keywords(frame)
        elif selected == "Sumber":
            with st.container(key="night"):
                charts.sources(data.sources(dataset, **filters.query))
        else:
            with st.container(key="night"):
                forecasting.render()
