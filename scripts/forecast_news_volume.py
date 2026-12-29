"""Evaluasi offline prediksi satu hari ke depan untuk volume artikel arsip IndoNews."""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date, timedelta
from itertools import pairwise
from pathlib import Path

import duckdb
import numpy as np
import polars as pl
import sklearn
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SOURCE = ROOT / "data/processed/indonesian_news_dashboard.parquet"
DEFAULT_OUTPUT = ROOT / "data/forecasting"
LAGS = (1, 7, 14, 28)
ROLLING_WINDOWS = (7, 28)
FEATURE_NAMES = (
    "lag_1", "lag_7", "lag_14", "lag_28",
    "rolling_7_shift_1", "rolling_28_shift_1",
    "dow_sin", "dow_cos", "month_sin", "month_cos",
)
MODEL_PARAMS = {
    "n_estimators": 300,
    "max_depth": 8,
    "min_samples_leaf": 3,
    "random_state": 42,
    "n_jobs": 1,
}


def aggregate_daily(source: Path) -> tuple[list[tuple[date, int]], int]:
    """Agregasi langsung di DuckDB; hanya satu baris per tanggal dikirim ke Python."""
    with duckdb.connect() as con:
        rows = con.execute("""
            SELECT TRY_CAST(date AS DATE) AS day, COUNT(*)::BIGINT AS articles
            FROM read_parquet(?)
            GROUP BY 1 ORDER BY 1 NULLS LAST
        """, [str(source)]).fetchall()
    daily = [(day, int(count)) for day, count in rows if day is not None]
    invalid_rows = sum(int(count) for day, count in rows if day is None)
    if not daily:
        raise ValueError("Tidak ada tanggal valid pada sumber Parquet.")
    return daily, invalid_rows


def calendar_coverage(daily: list[tuple[date, int]]) -> dict:
    """Catat celah sebagai tidak teramati; jangan beri nilai target nol."""
    days = [day for day, _ in daily]
    if days != sorted(set(days)):
        raise ValueError("Agregat harian harus unik dan terurut.")
    gaps = []
    runs = []
    run_start = days[0]
    for previous, current in pairwise(days):
        distance = (current - previous).days
        if distance > 1:
            gaps.append({
                "after": previous.isoformat(),
                "before": current.isoformat(),
                "missing_days": distance - 1,
            })
            runs.append((run_start, previous))
            run_start = current
    runs.append((run_start, days[-1]))
    longest_start, longest_end = max(
        runs, key=lambda pair: ((pair[1] - pair[0]).days + 1, -pair[0].toordinal())
    )
    missing_dates = [
        (date.fromisoformat(gap["after"]) + timedelta(days=offset)).isoformat()
        for gap in gaps for offset in range(1, gap["missing_days"] + 1)
    ]
    return {
        "first_date": days[0].isoformat(),
        "last_date": days[-1].isoformat(),
        "observed_days": len(days),
        "calendar_days": (days[-1] - days[0]).days + 1,
        "missing_day_count": len(missing_dates),
        "missing_dates": missing_dates,
        "gaps": gaps,
        "continuous_runs": [
            {"start": start.isoformat(), "end": end.isoformat(),
             "days": (end - start).days + 1}
            for start, end in runs
        ],
        "selected_run": {
            "start": longest_start.isoformat(),
            "end": longest_end.isoformat(),
            "days": (longest_end - longest_start).days + 1,
        },
    }


def make_supervised(
    daily: list[tuple[date, int]], selected_run: dict
) -> tuple[list[date], np.ndarray, np.ndarray]:
    """Setiap fitur pada hari t hanya memakai target sebelum t dan kalender t."""
    start = date.fromisoformat(selected_run["start"])
    end = date.fromisoformat(selected_run["end"])
    counts = dict(daily)
    days = [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
    if any(day not in counts for day in days):
        raise ValueError("Rentang model mengandung tanggal yang tidak teramati.")
    if len(days) <= max(LAGS):
        raise ValueError("Rentang kontinu terlalu pendek untuk lag 28 hari.")
    volume = np.asarray([counts[day] for day in days], dtype=float)
    features = []
    for index in range(max(LAGS), len(days)):
        day = days[index]
        dow = day.weekday()
        month = day.month - 1
        features.append([
            *(volume[index - lag] for lag in LAGS),
            *(volume[index - window:index].mean() for window in ROLLING_WINDOWS),
            math.sin(2 * math.pi * dow / 7),
            math.cos(2 * math.pi * dow / 7),
            math.sin(2 * math.pi * month / 12),
            math.cos(2 * math.pi * month / 12),
        ])
    return days[max(LAGS):], np.asarray(features, dtype=float), volume[max(LAGS):]


def chronological_splits(sample_count: int) -> dict[str, slice]:
    """Bagi sampel menurut waktu: 60% latih, 20% validasi, sisanya uji."""
    train_end = int(0.6 * sample_count)
    validation_end = train_end + int(0.2 * sample_count)
    if train_end < 1 or validation_end <= train_end or validation_end >= sample_count:
        raise ValueError("Sampel tidak cukup untuk train/validation/test.")
    return {
        "train": slice(0, train_end),
        "validation": slice(train_end, validation_end),
        "test": slice(validation_end, sample_count),
    }


def evaluate(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float]:
    return {
        "mae": float(mean_absolute_error(actual, predicted)),
        "rmse": float(math.sqrt(mean_squared_error(actual, predicted))),
        "r2": float(r2_score(actual, predicted)),
    }


def experiment(daily: list[tuple[date, int]]) -> tuple[pl.DataFrame, dict, dict]:
    coverage = calendar_coverage(daily)
    dates, features, actual = make_supervised(daily, coverage["selected_run"])
    splits = chronological_splits(len(actual))
    model = RandomForestRegressor(**MODEL_PARAMS)
    model.fit(features[splits["train"]], actual[splits["train"]])
    metrics = {}
    predictions = []
    for split_name in ("validation", "test"):
        part = splits[split_name]
        forecasts = {
            "persistence": features[part, 0],
            "seasonal_naive_7d": features[part, 1],
            "random_forest": model.predict(features[part]),
        }
        metrics[split_name] = {
            name: evaluate(actual[part], values) for name, values in forecasts.items()
        }
        for index in range(part.start, part.stop):
            offset = index - part.start
            predictions.append({
                "date": dates[index],
                "split": split_name,
                "actual_articles": int(actual[index]),
                **{name: float(values[offset]) for name, values in forecasts.items()},
            })
    best = min(
        metrics["validation"],
        key=lambda name: (metrics["validation"][name]["mae"],
                          metrics["validation"][name]["rmse"]),
    )
    split_metadata = {
        name: {"samples": part.stop - part.start,
               "start": dates[part.start].isoformat(),
               "end": dates[part.stop - 1].isoformat()}
        for name, part in splits.items()
    }
    metadata = {
        "software_versions": {
            "python": sys.version.split()[0],
            "duckdb": duckdb.__version__,
            "polars": pl.__version__,
            "numpy": np.__version__,
            "scikit_learn": sklearn.__version__,
        },
        "target": "jumlah artikel harian dalam arsip IndoNews, bukan seluruh berita Indonesia",
        "forecast_horizon": "satu hari ke depan; lag aktual hari sebelumnya harus tersedia",
        "missing_date_policy": "tidak teramati; tidak diisi nol",
        "daily_coverage": coverage,
        "feature_names": list(FEATURE_NAMES),
        "feature_policy": "lag dan rolling mean memakai hari sebelum target; kalender target diketahui",
        "samples": len(actual),
        "split_policy": "kronologis 60% train, 20% validation, sisa test; tanpa shuffle",
        "splits": split_metadata,
        "random_forest_parameters": MODEL_PARAMS,
        "best_method_by_validation_mae": best,
        "metrics": metrics,
        "limitations": [
            "Hanya rentang kontinu terpanjang yang dipakai untuk pelatihan dan evaluasi.",
            "Prediksi satu hari memakai volume aktual dari hari-hari sebelumnya, termasuk dalam periode test.",
            "Cakupan arsip dan perubahan pengumpulan data dapat menggeser volume harian.",
        ],
    }
    return pl.DataFrame(predictions), metrics, metadata


def run(source: Path, output_dir: Path) -> dict:
    source = source.resolve()
    output_dir = output_dir.resolve()
    if not source.is_file():
        raise FileNotFoundError(source)
    if source.parent == output_dir:
        raise ValueError("Folder output harus terpisah dari Parquet sumber.")
    daily, invalid_rows = aggregate_daily(source)
    prediction_frame, metrics, metadata = experiment(daily)
    metadata["source"] = {"file": source.name, "bytes": source.stat().st_size,
                          "modified_time_ns": source.stat().st_mtime_ns,
                          "valid_date_articles": sum(count for _, count in daily),
                          "invalid_date_articles": invalid_rows}
    output_dir.mkdir(parents=True, exist_ok=True)
    pl.DataFrame({"date": [day for day, _ in daily],
                  "articles": [count for _, count in daily]}).write_parquet(
        output_dir / "daily_article_volume.parquet"
    )
    prediction_frame.write_parquet(output_dir / "forecast_predictions.parquet")
    (output_dir / "forecast_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (output_dir / "forecast_metadata.json").write_text(
        json.dumps(metadata, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    result = run(args.source, args.output_dir)
    print(json.dumps({"best_method": result["best_method_by_validation_mae"],
                      "splits": result["splits"], "metrics": result["metrics"]},
                     indent=2))


if __name__ == "__main__":
    main()
