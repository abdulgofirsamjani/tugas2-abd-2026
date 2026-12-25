"""Ringkasan editorial, peringkat sumber, dan artikel terbaru."""

from html import escape

import streamlit as st

from . import analytics, charts, data
from .formatting import number, period, scope, stat


def ranking(frame) -> None:
    st.subheader("Sumber teratas")
    if frame.is_empty():
        st.caption("Tidak ada domain yang dapat dibaca.")
        return
    maximum = frame["articles"].max()
    items = "".join(
        f'<li style="--share:{count / maximum:.3%}"><span>{escape(domain)}</span>'
        f'<b>{number(count)}</b></li>' for domain, count in frame.head(8).iter_rows()
    )
    st.html(f'<ol class="ranking">{items}</ol>')
    st.caption("Jumlah artikel per domain. Lihat daftar lengkap di Analisis → Sumber.")


def recent(frame) -> None:
    st.subheader("Artikel terbaru")
    items = []
    for article in frame.iter_rows(named=True):
        title = escape(article["title"] or "Tanpa judul")
        link = (article["link"] or "").strip()
        if link.lower().startswith(("https://", "http://")):
            title = f'<a href="{escape(link)}" target="_blank" rel="noopener noreferrer">{title}</a>'
        day = article["date"]
        stamp = day.strftime("%d/%m/%Y") if day else "—"
        items.append(f"<li><span>{title}</span><time>{stamp}</time></li>")
    st.html('<ol class="recent">' + "".join(items) + "</ol>")


def render(dataset, filters) -> None:
    st.title("Ringkasan")
    st.caption(scope(filters))
    with st.spinner("Menghitung tren pemberitaan…"):
        trend = data.trend(dataset, interval=filters.interval, **filters.query)
    lead, side = st.columns([8, 4], gap="medium")
    with lead, st.container(key="night"):
        charts.trend(trend, filters.interval, overview=True)
    with side, st.spinner("Mengurutkan sumber…"):
        with st.container(key="night_sources"):
            ranking(data.sources(dataset, **filters.query))

    with st.spinner("Menghitung ringkasan…"):
        totals = filters.totals(dataset)
    if not totals["total_articles"]:
        st.info("Tidak ada artikel yang cocok. Ubah kata kunci atau rentang tanggal di Filter.")
        return
    peak = charts.peak_row(trend)
    left, middle, right = st.columns([5, 3, 4], gap="medium")
    with left:
        stat(totals["total_articles"], f"artikel terfilter · {number(totals['unique_links'])} URL unik")
    with middle:
        stat(totals["avg_body_chars"], "karakter rata-rata isi artikel")
    with right:
        if peak:
            stat(peak["articles"], f"artikel pada {period(peak['period'], filters.interval)}")
        else:
            stat(None, "Tidak ada periode dengan tanggal valid")

    words, articles = st.columns([7, 5], gap="medium")
    with words:
        st.subheader("Kata populer")
        show = st.toggle("Tampilkan frekuensi kata", key="overview_words")
        if show:
            with st.spinner("Menghitung frekuensi kata…"):
                frame = analytics.get_words(dataset, filters)
            if frame.is_empty():
                st.caption("Tidak ada kata yang dapat dihitung.")
            else:
                analytics.word_list(frame.head(12), filters.keyword_source)
    with articles, st.spinner("Membaca artikel terbaru…"):
        recent(data.articles(dataset, limit=3, **filters.query))
