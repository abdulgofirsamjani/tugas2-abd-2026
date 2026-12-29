"""Ringkasan editorial, peringkat sumber, dan artikel terbaru."""

from html import escape

import streamlit as st

from . import analytics, charts, data
from .formatting import number, period, scope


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


def insights(info, totals, trend, sources, interval: str) -> None:
    """Lima interpretasi berbasis agregat yang sesuai cakupan sumber dan filter."""
    total = info["total_articles"]
    invalid = info["invalid_dates"]
    valid = total - invalid
    unique = info["unique_links"]

    def percent(part, whole):
        return f"{100 * part / whole:.1f}".replace(".", ",") if whole else "0"
    peak = charts.peak_row(trend)
    top = sources.row(0, named=True) if not sources.is_empty() else None
    peak_text = (
        f"{number(peak['articles'])} artikel pada {period(peak['period'], interval)}"
        if peak else "tidak ada periode bertanggal valid"
    )
    source_text = (
        f"{escape(top['domain'])} menyumbang {number(top['articles'])} artikel "
        f"({percent(top['articles'], totals['total_articles'])}% dari hasil filter)"
        if top else "tidak ada domain yang dapat dihitung pada hasil filter"
    )
    body = totals["avg_body_chars"]
    body_text = (
        f"{body:,.1f}".replace(",", "_").replace(".", ",").replace("_", ".") + " karakter"
        if body is not None else "belum dapat dihitung"
    )
    items = (
        (f"{number(valid)} dari {number(total)} artikel pada sumber aktif memiliki tanggal valid; "
         f"{number(invalid)} ({percent(invalid, total)}%) tidak masuk grafik waktu."),
        (f"{number(unique)} URL unik terdapat pada {number(total)} baris. URL berulang "
         "tidak otomatis berarti isi artikelnya duplikat."),
        (f"Puncak pada filter saat ini adalah {peak_text}; angka ini mencerminkan volume "
         "dalam arsip, bukan seluruh pemberitaan Indonesia."),
        (f"Domain sumber teratas pada filter saat ini: {source_text}. Domain menunjukkan "
         "asal URL, bukan kategori atau wilayah berita."),
        (f"Rata-rata panjang isi artikel pada hasil filter adalah {body_text}. Panjang "
         "teks tidak mengukur mutu atau sentimen berita."),
    )
    st.subheader("Lima insight dari arsip")
    st.html('<ol class="insights">' + "".join(f"<li>{item}</li>" for item in items) + "</ol>")


def render(dataset, filters) -> None:
    st.title("Ringkasan")
    st.caption(scope(filters))
    with st.spinner("Menghitung tren pemberitaan…"):
        trend = data.trend(dataset, interval=filters.interval, **filters.query)
    lead, side = st.columns([8, 4], gap="medium")
    with lead, st.container(key="night"):
        charts.trend(trend, filters.interval, overview=True)
    with side, st.spinner("Mengurutkan sumber…"):
        source_frame = data.sources(dataset, **filters.query)
        with st.container(key="night_sources"):
            ranking(source_frame)

    with st.spinner("Menghitung ringkasan…"):
        totals = filters.totals(dataset)
    if not totals["total_articles"]:
        st.info("Tidak ada artikel yang cocok. Ubah kata kunci atau rentang tanggal di Filter.")
        return
    peak = charts.peak_row(trend)
    left, middle, right = st.columns([5, 3, 4], gap="medium")
    with left:
        st.metric(f"Artikel terfilter · {number(totals['unique_links'])} URL unik",
                  number(totals["total_articles"]))
    with middle:
        st.metric("Rata-rata panjang isi · karakter", number(totals["avg_body_chars"]))
    with right:
        if peak:
            st.metric(f"Puncak · {period(peak['period'], filters.interval)}", number(peak["articles"]))
        else:
            st.metric("Puncak · tanpa tanggal valid", "—")

    with st.container(key="night_insights"):
        insights(data.dataset_info(dataset), totals, trend, source_frame, filters.interval)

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
                analytics.word_list(frame.head(12), filters.keyword_source,
                                    global_snapshot=dataset.dashboard)
    with articles, st.spinner("Membaca artikel terbaru…"):
        recent(data.articles(dataset, limit=3, **filters.query))
