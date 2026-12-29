"""Grafik Plotly untuk agregasi artikel dan teks."""

import plotly.graph_objects as go
import streamlit as st

from src.news_analytics import PERIODS

from .formatting import number, period

CYAN = "#2BE4FF"
BLUE = "#3566D6"


def plot(fig: go.Figure, *, height: int, title: str, legend: bool = False) -> None:
    fig.update_layout(
        title={"text": title, "font": {"size": 16}}, template="plotly_dark", height=height,
        autosize=True,
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        font={"family": "Inter, system-ui, sans-serif", "color": "#bac6e3", "size": 12},
        margin={"l": 12, "r": 18, "t": 52, "b": 62 if legend else 42},
        showlegend=legend, separators=",.",
        legend={"orientation": "h", "x": 0, "y": -0.2, "yanchor": "top"},
        hoverlabel={"bgcolor": "#0D1430", "font_color": "#EEF4FF"},
        bargap=.24,
    )
    fig.update_xaxes(automargin=True, zeroline=False, showgrid=False)
    fig.update_yaxes(automargin=True, zeroline=False, gridcolor="rgba(255,255,255,.08)")
    st.plotly_chart(fig, width="stretch", theme=None,
                    config={"displaylogo": False, "scrollZoom": False})


def peak_row(frame):
    if not frame.height:
        return None
    return frame.row(frame["articles"].arg_max(), named=True)


def trend(frame, interval: str, *, overview: bool = False) -> None:
    peak = peak_row(frame)
    if peak is None:
        st.subheader("Tren Artikel")
        st.caption("Tidak ada artikel bertanggal valid untuk filter ini.")
        return
    label = period(peak["period"], interval)
    st.subheader(f"Puncak pemberitaan jatuh pada {label}" if overview else "Tren Artikel")
    dates = frame["period"].to_list()
    counts = frame["articles"].to_list()
    fig = go.Figure()
    if overview:
        fig.add_bar(
            x=dates, y=counts, name="Artikel",
            marker_color=[CYAN if n == peak["articles"] else BLUE for n in counts],
            customdata=[period(day, interval) for day in dates],
            hovertemplate="%{customdata}<br>%{y:,.0f} artikel<extra></extra>",
        )
    else:
        fig.add_scatter(
            x=dates, y=counts, name="Artikel", mode="lines" if len(dates) > 1 else "markers",
            line={"color": CYAN, "width": 2.5}, fill="tozeroy", fillcolor="rgba(43,228,255,.10)",
            hovertemplate="%{y:,.0f} artikel<extra></extra>",
        )
        fig.add_scatter(
            x=dates, y=frame["moving_average"].to_list(), name="Rata-rata bergerak",
            mode="lines", line={"color": "#93a9ff", "dash": "dot"},
            hovertemplate="Rata-rata %{y:,.1f}<extra></extra>",
        )
        fig.update_layout(hovermode="x unified")
    date_format = {"Tahunan": "%Y", "Bulanan": "%m/%Y"}.get(interval, "%d/%m/%Y")
    fig.update_xaxes(title_text="Periode publikasi", tickformat=date_format,
                     hoverformat=date_format, nticks=6)
    if len(dates) <= 5:
        fig.update_xaxes(tickmode="array", tickvals=dates)
    fig.update_yaxes(title_text="Jumlah artikel", rangemode="tozero", tickformat=",.0f")
    plot(fig, height=310 if overview else 380,
         title="Volume artikel menurut waktu", legend=not overview)
    detail = "Hanya artikel bertanggal valid."
    if not overview:
        detail += f" Rata-rata bergerak dihitung dari {PERIODS[interval][2]} periode."
    st.caption(f"{interval} · {number(sum(counts))} artikel. {detail}")


def bars(labels, values, *, title: str, x_axis: str, y_axis: str, color: str) -> None:
    fig = go.Figure(go.Bar(
        x=values, y=labels, orientation="h", marker_color=color,
        hovertemplate="%{y}<br>%{x:,.0f}<extra></extra>",
    ))
    fig.update_xaxes(title_text=x_axis, rangemode="tozero", tickformat=",.0f", nticks=5)
    fig.update_yaxes(title_text=y_axis, type="category", autorange="reversed")
    plot(fig, height=380, title=title)


def length_histogram(frame) -> go.Figure:
    """Histogram tertimbang dari bin panjang isi yang sudah dihitung DuckDB."""
    part = frame.filter(frame["metric"] == "Isi berita").sort("length_bin")
    fig = go.Figure(go.Histogram(
        x=[int(value) + 500 for value in part["length_bin"]],
        y=part["articles"].to_list(), histfunc="sum",
        xbins={"start": 0, "end": 21000, "size": 1000},
        marker_color=BLUE, hovertemplate="%{x:,.0f} karakter<br>%{y:,.0f} artikel<extra></extra>",
    ))
    fig.update_xaxes(title_text="Panjang isi (karakter; bin 1.000)", tickformat=",.0f")
    fig.update_yaxes(title_text="Jumlah artikel", rangemode="tozero", tickformat=",.0f")
    return fig


def distribution(frame) -> None:
    st.subheader("Distribusi Panjang Artikel")
    specs = (("Judul", 25, 200, CYAN), ("Isi berita", 1000, 20000, BLUE))
    for col, (metric, step, maximum, color) in zip(st.columns([5, 7], gap="medium"), specs):
        with col:
            st.caption(f"{metric} · jumlah karakter")
            part = frame.filter(frame["metric"] == metric).sort("length_bin")
            if part.is_empty():
                st.caption("Tidak ada teks untuk dihitung.")
                continue
            labels = [
                f"{number(v)}+" if v >= maximum else f"{number(v)}–{number(v + step - 1)}"
                for v in part["length_bin"]
            ]
            bars(labels, part["articles"].to_list(),
                 title=f"Distribusi panjang {metric.lower()}", x_axis="Jumlah artikel",
                 y_axis="Rentang karakter", color=color)
    if not frame.filter(frame["metric"] == "Isi berita").is_empty():
        plot(length_histogram(frame), height=360, title="Histogram panjang isi berita")
        st.caption("Histogram memakai jumlah artikel per bin dari agregasi DuckDB; bin terakhir mencakup 20.000 karakter atau lebih.")


def sources(frame) -> None:
    st.subheader("Domain Sumber Teratas")
    if frame.is_empty():
        st.caption("Tidak ada domain yang dapat dibaca pada hasil ini.")
        return
    bars(frame["domain"].to_list(), frame["articles"].to_list(),
         title="Domain sumber teratas", x_axis="Jumlah artikel", y_axis="Domain sumber",
         color=CYAN)


def keywords(frame) -> None:
    st.subheader("Kata Populer")
    if frame.is_empty():
        st.caption("Tidak ada kata yang dapat dihitung.")
        return
    bars(frame["keyword"].to_list(), frame["frequency"].to_list(),
         title="Kata populer", x_axis="Kemunculan dalam sampel", y_axis="Kata",
         color=CYAN)
