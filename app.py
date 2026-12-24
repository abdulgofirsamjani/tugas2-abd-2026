"""Pratinjau dashboard IndoNews Analytics yang terhubung ke backend Phase 2."""

import plotly.graph_objects as go
import streamlit as st

from src import pipeline
from src.cache import (
    cached_ringkasan_dataset,
    cached_top_n,
    cached_tren_artikel,
)


WINDOW_BY_INTERVAL = {
    "1 DAY": (7, "ma_7d", "MA 7 Hari"),
    "1 MONTH": (3, "ma_3_bulan", "MA 3 Bulan"),
    "1 YEAR": (2, "ma_2_tahun", "MA 2 Tahun"),
}

st.set_page_config(
    page_title="IndoNews Analytics",
    page_icon="📰",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.title("📰 IndoNews Analytics")
st.caption(
    "Dashboard Analitik Interaktif — Tugas 2 Analisis Big Data "
    "(esteler-ai/idn-news-az)"
)

try:
    snapshot = pipeline.get_snapshot()
except (FileNotFoundError, ValueError, RuntimeError, PermissionError) as exc:
    st.info(str(exc))
    st.stop()

st.sidebar.header("🔍 Pengaturan Pratinjau")
interval = st.sidebar.selectbox(
    "Interval Agregasi:",
    options=list(WINDOW_BY_INTERVAL.keys()),
    index=1,
)
jumlah_baris = st.sidebar.slider(
    "Jumlah Baris Tabel Artikel:",
    min_value=10,
    max_value=100,
    value=20,
    step=10,
)
st.sidebar.caption(f"Revisi snapshot: `{snapshot.revision[:12]}...`")

ringkasan = cached_ringkasan_dataset(snapshot).row(0, named=True)

total_artikel = int(ringkasan["total_artikel"])
url_unik = int(ringkasan["url_unik"])
rata_panjang = ringkasan["rata_panjang_artikel"]
tanggal_puncak = ringkasan["tanggal_puncak"]
volume_puncak = int(ringkasan["volume_puncak"])

col1, col2, col3, col4 = st.columns(4)
col1.metric("Total Artikel", f"{total_artikel:,}")
col2.metric("URL Unik", f"{url_unik:,}")
col3.metric(
    "Rata-rata Panjang Isi",
    f"{rata_panjang:,.0f} kar" if rata_panjang is not None else "—",
)
col4.metric(
    "Tanggal Puncak",
    str(tanggal_puncak) if tanggal_puncak is not None else "—",
    help=f"Volume puncak: {volume_puncak:,} artikel",
)

tab_tren, tab_tabel = st.tabs(["📈 Tren Temporal", "📋 Cuplikan Artikel"])

with tab_tren:
    st.subheader("Tren Volume Pemberitaan dan Rata-rata Bergerak")
    window_size, ma_col, ma_label = WINDOW_BY_INTERVAL[interval]
    df_tren = cached_tren_artikel(snapshot, interval, window_size=window_size)

    if not df_tren.is_empty():
        periode = df_tren["periode_waktu"].to_list()
        volume = df_tren["volume"].to_list()
        moving_avg = df_tren[ma_col].to_list()

        fig_tren = go.Figure()
        fig_tren.add_trace(
            go.Scatter(
                x=periode,
                y=volume,
                mode="lines",
                name="Volume Artikel",
                line=dict(color="#93c5fd", width=1.5),
            )
        )
        fig_tren.add_trace(
            go.Scatter(
                x=periode,
                y=moving_avg,
                mode="lines",
                name=ma_label,
                line=dict(color="#1d4ed8", width=2.5),
            )
        )
        fig_tren.update_layout(
            template="plotly_white",
            hovermode="x unified",
            xaxis=dict(rangeslider=dict(visible=True)),
            yaxis_title="Jumlah Artikel",
        )
        st.plotly_chart(fig_tren, width="stretch")
    else:
        st.warning("Tidak ada data bertanggal valid pada snapshot saat ini.")

    st.dataframe(df_tren, width="stretch", hide_index=True)

with tab_tabel:
    st.subheader("Cuplikan Artikel Terbaru")
    df_artikel = cached_top_n(snapshot, jumlah_baris, order_by="terbaru")
    st.dataframe(df_artikel, width="stretch", hide_index=True)
