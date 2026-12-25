"""Build the lightweight dashboard snapshot and its validation/keyword index."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import uuid

import duckdb
import polars as pl


ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.utils import frekuensi_kata  # noqa: E402


PROCESSED_DIR = ROOT / "data" / "processed"
SOURCE_FILE = PROCESSED_DIR / "indonesian_news_processed.parquet"
OUTPUT_FILE = PROCESSED_DIR / "indonesian_news_dashboard.parquet"
VALIDATION_FILE = PROCESSED_DIR / "validation_dashboard.json"
EXPECTED_TOTAL_ROWS = 1_041_398
KEYWORD_SAMPLE_LIMIT = 10_000
KEYWORD_OUTPUT_LIMIT = 100
REQUIRED_COLUMNS = ("date", "link", "title", "text", "panjang_judul", "panjang_isi")
OUTPUT_COLUMNS = ("date", "link", "title", "title_chars", "body_chars", "domain")


def sql_string(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def keyword_rows(sample: list[tuple], index: int, source_field: str) -> list[dict]:
    def batches():
        for start in range(0, len(sample), 1_000):
            values = [row[index] for row in sample[start:start + 1_000]]
            yield pl.DataFrame(
                {source_field: values}, schema={source_field: pl.String}
            ).lazy()

    frame = frekuensi_kata(batches(), source_field, KEYWORD_OUTPUT_LIMIT)
    return [
        {"keyword": keyword, "frequency": int(frequency)}
        for keyword, frequency in frame.iter_rows()
    ]


def export() -> dict:
    if not SOURCE_FILE.is_file():
        raise FileNotFoundError(f"Processed Parquet tidak ditemukan: {SOURCE_FILE}")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    temp_output = PROCESSED_DIR / f".{OUTPUT_FILE.stem}.{uuid.uuid4().hex}.tmp.parquet"
    temp_validation = PROCESSED_DIR / f".{VALIDATION_FILE.stem}.{uuid.uuid4().hex}.tmp.json"

    try:
        with tempfile.TemporaryDirectory(prefix="indonews-dashboard-spill-") as spill_dir:
            con = duckdb.connect(database=":memory:")
            try:
                con.execute("SET threads = 1")
                con.execute("SET memory_limit = '1.5GB'")
                con.execute("SET preserve_insertion_order = false")
                con.execute(f"SET temp_directory = {sql_string(spill_dir)}")

                source_schema = con.execute(
                    "DESCRIBE SELECT * FROM read_parquet(?)",
                    [str(SOURCE_FILE)],
                ).fetchall()
                source_columns = {row[0] for row in source_schema}
                missing = [name for name in REQUIRED_COLUMNS if name not in source_columns]
                if missing:
                    raise ValueError(
                        "Kolom wajib tidak tersedia pada processed Parquet: "
                        + ", ".join(missing)
                    )

                copy_sql = f"""
                    COPY (
                        SELECT
                            date,
                            link,
                            title,
                            COALESCE(panjang_judul, LENGTH(CAST(title AS VARCHAR)))::BIGINT
                                AS title_chars,
                            COALESCE(panjang_isi, LENGTH(CAST(text AS VARCHAR)))::BIGINT
                                AS body_chars,
                            REGEXP_REPLACE(
                                REGEXP_EXTRACT(LOWER(COALESCE(link, '')),
                                               '^https?://([^/:?#]+)', 1),
                                '^www[.]', ''
                            ) AS domain
                        FROM read_parquet(?)
                    ) TO {sql_string(temp_output)}
                    (FORMAT PARQUET, COMPRESSION ZSTD)
                """
                con.execute(copy_sql, [str(SOURCE_FILE)]).fetchall()

                output_schema = con.execute(
                    "DESCRIBE SELECT * FROM read_parquet(?)", [str(temp_output)]
                ).fetchall()
                output_columns = tuple(row[0] for row in output_schema)
                if output_columns != OUTPUT_COLUMNS:
                    raise ValueError(
                        "Kolom dashboard tidak sesuai: " + ", ".join(output_columns)
                    )

                stats = con.execute(
                    """
                    SELECT
                        COUNT(*)::BIGINT AS total_rows,
                        COUNT(DISTINCT NULLIF(TRIM(link), ''))::BIGINT AS unique_urls,
                        MIN(TRY_CAST(date AS DATE)) AS first_date,
                        MAX(TRY_CAST(date AS DATE)) AS last_date,
                        COUNT(*) FILTER (WHERE TRY_CAST(date AS DATE) IS NULL)::BIGINT
                            AS invalid_dates,
                        COUNT(*) FILTER (WHERE NULLIF(TRIM(title), '') IS NULL)::BIGINT
                            AS missing_titles,
                        COUNT(*) FILTER (WHERE COALESCE(body_chars, 0) = 0)::BIGINT
                            AS missing_bodies,
                        COUNT(*) FILTER (WHERE NULLIF(TRIM(link), '') IS NULL)::BIGINT
                            AS missing_links,
                        ROUND(AVG(title_chars), 1) AS avg_title_chars,
                        ROUND(AVG(body_chars), 1) AS avg_body_chars
                    FROM read_parquet(?)
                    """,
                    [str(temp_output)],
                ).fetchone()
                if stats[0] != EXPECTED_TOTAL_ROWS:
                    raise ValueError(
                        f"Jumlah baris dashboard {stats[0]:,}; seharusnya "
                        f"{EXPECTED_TOTAL_ROWS:,}."
                    )

                sample_cursor = con.execute(
                    """
                    SELECT title, text
                    FROM read_parquet(?)
                    ORDER BY HASH(COALESCE(link, title, text, '')),
                             COALESCE(link, ''), COALESCE(title, ''), COALESCE(text, '')
                    LIMIT ?
                    """,
                    [str(SOURCE_FILE), KEYWORD_SAMPLE_LIMIT],
                )
                sample: list[tuple] = []
                while batch := sample_cursor.fetchmany(500):
                    sample.extend(batch)

                summary = {
                    "total_rows": int(stats[0]),
                    "unique_urls": int(stats[1]),
                    "date_range": {
                        "start": str(stats[2]) if stats[2] is not None else None,
                        "end": str(stats[3]) if stats[3] is not None else None,
                    },
                    "file_size_bytes": temp_output.stat().st_size,
                    "invalid_dates": int(stats[4]),
                    "missing_titles": int(stats[5]),
                    "missing_bodies": int(stats[6]),
                    "missing_links": int(stats[7]),
                    "avg_title_chars": float(stats[8]) if stats[8] is not None else None,
                    "avg_body_chars": float(stats[9]) if stats[9] is not None else None,
                    "file_count": 1,
                    "columns": list(OUTPUT_COLUMNS),
                    "keyword_sample_rows": len(sample),
                    "keywords": {
                        "title": keyword_rows(sample, 0, "title"),
                        "text": keyword_rows(sample, 1, "text"),
                    },
                }
                temp_validation.write_text(
                    json.dumps(summary, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8",
                )
            finally:
                con.close()

        temp_output.replace(OUTPUT_FILE)
        temp_validation.replace(VALIDATION_FILE)
        return summary
    finally:
        temp_output.unlink(missing_ok=True)
        temp_validation.unlink(missing_ok=True)


def main() -> None:
    print(json.dumps(export(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
