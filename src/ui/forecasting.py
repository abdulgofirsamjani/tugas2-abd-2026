"""Tampilan hasil forecasting offline, tanpa pelatihan saat aplikasi berjalan."""

import json
from pathlib import Path

import plotly.graph_objects as go
import polars as pl
import streamlit as st

from . import charts

ARTIFACT_DIR = Path(__file__).resolve().parents[2] / "data/forecasting"
METHODS = {
    "Persistence": "persistence",
    "Seasonal Naive (7 hari)": "seasonal_naive_7d",
    "Random Forest": "random_forest",
}


def load_artifacts(directory: Path = ARTIFACT_DIR) -> tuple[pl.DataFrame, dict, dict]:
    """Baca prediksi dan metrik kecil yang dibuat offline oleh script penelitian."""
    predictions = pl.read_parquet(directory / "forecast_predictions.parquet")
    metrics = json.loads((directory / "forecast_metrics.json").read_text(encoding="utf-8"))
    metadata = json.loads((directory / "forecast_metadata.json").read_text(encoding="utf-8"))
    required = {"date", "split", "actual_articles", *METHODS.values()}
    if predictions.is_empty() or not required.issubset(predictions.columns):
        raise ValueError("Skema prediksi forecasting tidak lengkap.")
    if not {"train", "validation", "test"}.issubset(metadata.get("splits", {})):
        raise ValueError("Metadata split forecasting tidak lengkap.")
    if not {"validation", "test"}.issubset(metrics):
        raise ValueError("Metrik forecasting tidak lengkap.")
    return predictions, metrics, metadata


def decimal(value: float, places: int = 2) -> str:
    return f"{value:,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def render() -> None:
    st.subheader("Forecasting volume artikel")
    try:
        predictions, metrics, metadata = load_artifacts(ARTIFACT_DIR)
    except (OSError, ValueError, json.JSONDecodeError, pl.exceptions.PolarsError):
        st.info("Artefak forecasting offline belum tersedia atau tidak lengkap. Hubungi pengelola aplikasi.")
        return

    st.caption("Prediksi satu hari ke depan untuk volume artikel dalam arsip IndoNews, bukan seluruh pemberitaan Indonesia. Model dilatih offline; grafik ini hanya membaca hasilnya.")
    st.caption("Filter arsip di sidebar tidak mengubah hasil eksperimen offline ini.")
    method_names = list(METHODS)
    best = metadata.get("best_method_by_validation_mae", "seasonal_naive_7d")
    default = next((i for i, name in enumerate(method_names) if METHODS[name] == best), 1)
    left, right = st.columns([3, 2], gap="medium")
    with left:
        method_label = st.selectbox("Metode prediksi", method_names, index=default,
                                    key="forecast_method")
    with right:
        split_label = st.selectbox("Periode evaluasi", ["Test", "Validation"],
                                   format_func={"Test": "Uji", "Validation": "Validasi"}.__getitem__,
                                   key="forecast_split")
    method = METHODS[method_label]
    split = split_label.lower()
    frame = predictions.filter(pl.col("split") == split).sort("date")
    if frame.is_empty():
        st.info("Tidak ada prediksi pada periode yang dipilih.")
        return

    fig = go.Figure()
    fig.add_scatter(x=frame["date"].to_list(), y=frame["actual_articles"].to_list(),
                    name="Aktual", mode="lines", line={"color": charts.CYAN, "width": 2.5})
    fig.add_scatter(x=frame["date"].to_list(), y=frame[method].to_list(),
                    name=method_label, mode="lines",
                    line={"color": "#93a9ff", "width": 2, "dash": "dot"})
    fig.update_layout(hovermode="x unified")
    fig.update_xaxes(title_text="Tanggal", tickformat="%d/%m/%Y")
    fig.update_yaxes(title_text="Artikel per hari", rangemode="tozero", tickformat=",.0f")
    charts.plot(fig, height=390, title="Volume aktual dan prediksi harian", legend=True)

    score = metrics[split][method]
    columns = st.columns(3)
    for column, label, key, places in zip(columns, ("MAE", "RMSE", "R²"),
                                          ("mae", "rmse", "r2"), (2, 2, 4)):
        with column:
            st.metric(label, decimal(score[key], places))

    st.caption("MAE dan RMSE lebih kecil lebih baik; R² lebih besar lebih baik. Nilai negatif berarti lebih buruk daripada prediksi rata-rata pada periode tersebut.")
    st.subheader("Perbandingan model")
    comparison = pl.DataFrame([
        {"Metode": label, "MAE": round(metrics[split][key]["mae"], 2),
         "RMSE": round(metrics[split][key]["rmse"], 2),
         "R²": round(metrics[split][key]["r2"], 4)}
        for label, key in METHODS.items()
    ])
    st.dataframe(comparison, hide_index=True, width="stretch")

    st.subheader("Pembagian waktu")
    for label in ("train", "validation", "test"):
        period = metadata["splits"][label]
        display_label = {"train": "Latih", "validation": "Validasi", "test": "Uji"}[label]
        st.caption(f"{display_label}: {period['start']} – {period['end']} · {period['samples']} sampel")

    chosen = metadata.get("best_method_by_validation_mae")
    if chosen == "seasonal_naive_7d":
        seasonal = metrics["test"]["seasonal_naive_7d"]
        forest = metrics["test"]["random_forest"]
        st.info(
            "Seasonal Naive 7 hari dipilih dari MAE validasi terendah. "
            f"Pada periode uji, MAE-nya {decimal(seasonal['mae'])}, dibanding "
            f"{decimal(forest['mae'])} untuk Random Forest; model pohon tidak menjadi metode utama."
        )
    st.caption("Tanggal tanpa rekaman tidak diisi nol. Prediksi dievaluasi satu hari ke depan dengan volume aktual hari sebelumnya tersedia; hasil ini bukan forecast banyak hari sekaligus.")
