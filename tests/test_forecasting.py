"""Pengujian forecasting memakai data kecil sintetis, tanpa dataset proyek."""

import math
from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from scripts.forecast_news_volume import (
    aggregate_daily,
    calendar_coverage,
    chronological_splits,
    evaluate,
    make_supervised,
)


def test_aggregate_daily_preserves_missing_dates(tmp_path):
    source = tmp_path / "articles.parquet"
    pl.DataFrame({"date": ["2024-01-01", "2024-01-01", "2024-01-03", "NaT", None]}).write_parquet(source)
    daily, invalid = aggregate_daily(source)
    assert daily == [(date(2024, 1, 1), 2), (date(2024, 1, 3), 1)]
    assert invalid == 2
    coverage = calendar_coverage(daily)
    assert coverage["missing_dates"] == ["2024-01-02"]
    assert coverage["missing_day_count"] == 1
    assert all(count > 0 for _, count in daily)


def test_lags_and_shifted_rolling_use_only_previous_days():
    start = date(2024, 1, 1)
    daily = [(start + timedelta(days=i), i + 1) for i in range(40)]
    selected = calendar_coverage(daily)["selected_run"]
    dates, features, targets = make_supervised(daily, selected)
    assert dates[0] == start + timedelta(days=28)
    assert targets[0] == 29
    assert features[0, :4].tolist() == [28, 22, 15, 1]
    assert features[0, 4] == pytest.approx(np.mean(range(22, 29)))
    assert features[0, 5] == pytest.approx(np.mean(range(1, 29)))
    assert features[0, 0] != targets[0]
    assert len(features) == 12


def test_chronological_split_has_no_overlap():
    splits = chronological_splits(399)
    assert [(s.start, s.stop) for s in splits.values()] == [(0, 239), (239, 318), (318, 399)]
    assert len(range(*splits["train"].indices(399))) == 239
    with pytest.raises(ValueError):
        chronological_splits(2)


def test_metrics_match_known_predictions():
    actual = np.asarray([1.0, 2.0, 3.0])
    predicted = np.asarray([1.0, 2.0, 4.0])
    scores = evaluate(actual, predicted)
    assert scores["mae"] == pytest.approx(1 / 3)
    assert scores["rmse"] == pytest.approx(math.sqrt(1 / 3))
    assert scores["r2"] == pytest.approx(0.5)
