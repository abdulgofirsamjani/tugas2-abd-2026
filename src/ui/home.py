"""Beranda dengan pencarian arsip dan statistik seluruh sumber."""

import streamlit as st

from . import data, globe, state
from .formatting import dots, number, period, source_kind


def hero() -> None:
    with st.container(key="orbit_hero"):
        with st.container(key="orbit_copy"):
            st.html("""
                <h1 class="headline">Jelajahi Indonesia<br>Melalui Jutaan<br>Berita.</h1>
                <p class="intro">Temukan tren, telusuri informasi, dan pahami dinamika
                pemberitaan digital Indonesia melalui analitik Big Data.</p>
            """)
            with st.form("topic", border=False):
                st.session_state.setdefault("home_search", st.session_state.news_search)
                st.text_input("Cari topik berita", placeholder="Cari topik berita...",
                              key="home_search", label_visibility="collapsed")
                with st.container(key="hero_actions", horizontal=True, gap=None):
                    st.form_submit_button("Mulai Eksplorasi", type="primary",
                                          on_click=state.search_from, args=("home_search", "Eksplorasi"))
                    st.form_submit_button("Lihat Analisis", on_click=state.search_from,
                                          args=("home_search", "Analisis"))
        globe.render()


# Hanya angka dari profil dataset yang dimasukkan ke dalam animasi.
COUNTERS = """
export default function() {
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const fmt=new Intl.NumberFormat("id-ID");
  const observer=new IntersectionObserver(entries => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      const el=e.target, n=Number(el.dataset.count), start=performance.now();
      observer.unobserve(el);
      function tick(now) {
        if (!el.isConnected) return;
        const x=Math.min(1,Math.max(0,(now-start)/1200));
        el.textContent=fmt.format(Math.round(n*(1-(1-x)**3)));
        if (x<1) requestAnimationFrame(tick);
      }
      requestAnimationFrame(tick);
    }
  });
  const frame=requestAnimationFrame(()=>{
    document.querySelectorAll(".story [data-count]").forEach(el=>observer.observe(el));
  });
  return () => {cancelAnimationFrame(frame); observer.disconnect()};
}
"""


def render(dataset, filters) -> None:
    hero()
    with st.spinner("Membaca arsip berita…"):
        info = data.dataset_info(dataset)
    start, end = info["first_date"], info["last_date"]
    articles, links = info["total_articles"], info["unique_links"]
    files = info["file_count"]
    article_label = "artikel mentah" if source_kind(dataset) == "Raw dataset" else "artikel setelah deduplikasi"
    dates = ""
    if start and end:
        years = str(start.year) if start.year == end.year else f"{start.year}–{end.year}"
        dates = f"""<section class="story right"><div class="big">{years}</div>
            <p>{period(start)} sampai {period(end)}</p></section>"""
    st.html(f"""
        <section class="story"><div class="big" data-count="{articles}">{number(articles)}</div>
            <h2>{article_label}.</h2><p>{source_kind(dataset)}</p></section>
        <section class="story right"><div class="big" data-count="{links}">{number(links)}</div>
            <h2>URL unik di antaranya.</h2></section>
        <section class="story"><h2>{number(files)} file Parquet. Satu titik, satu file.</h2>
            {dots(files)}</section>
        {dates}
        """)
    animate_totals = st.components.v2.component("orbit_counters", js=COUNTERS)
    animate_totals(key="orbit_counters")
