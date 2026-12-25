"""Export local IndoNews raw Parquet into a compact, validated HF artifact."""

from __future__ import annotations

import json
from pathlib import Path
import tempfile
import uuid

import duckdb


ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_FILE = PROCESSED_DIR / "indonesian_news_processed.parquet"
VALIDATION_FILE = PROCESSED_DIR / "validation.json"
REQUIRED_COLUMNS = ("date", "link", "title", "text")


def sql_string(value: str | Path) -> str:
    """Return a safely quoted SQL string literal for a COPY target or setting."""
    return "'" + str(value).replace("'", "''") + "'"


def parquet_files() -> list[Path]:
    files = sorted(
        (path.resolve() for path in RAW_DIR.rglob("*")
         if path.is_file() and path.suffix.casefold() == ".parquet"),
        key=lambda path: path.as_posix().casefold(),
    ) if RAW_DIR.is_dir() else []
    if not files:
        raise FileNotFoundError(f"Tidak ada file Parquet sumber di {RAW_DIR}.")
    return files


def export() -> dict:
    files = parquet_files()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    temp_output = PROCESSED_DIR / f".{OUTPUT_FILE.stem}.{uuid.uuid4().hex}.tmp.parquet"
    temp_validation = PROCESSED_DIR / f".{VALIDATION_FILE.stem}.{uuid.uuid4().hex}.tmp.json"
    try:
        with tempfile.TemporaryDirectory(prefix="indonews-duckdb-spill-") as spill_dir:
            con = duckdb.connect(database=":memory:")
            try:
                con.execute("SET memory_limit = '768MB'")
                con.execute("SET threads = 1")
                con.execute(f"SET temp_directory = {sql_string(spill_dir)}")

                source_paths = [str(path) for path in files]
                source_schema = con.execute(
                    "DESCRIBE SELECT * FROM read_parquet(?, union_by_name=true)",
                    [source_paths],
                ).fetchall()
                source_columns = {row[0] for row in source_schema}
                missing = [column for column in REQUIRED_COLUMNS if column not in source_columns]
                if missing:
                    raise ValueError(
                        "Kolom wajib tidak ditemukan pada Parquet sumber: "
                        + ", ".join(missing)
                    )

                copy_sql = f"""
                    COPY (
                        WITH ranked AS (
                            SELECT
                                date,
                                link,
                                title,
                                text,
                                COUNT(*) OVER (
                                    PARTITION BY date, link, title, text
                                )::BIGINT AS salinan,
                                ROW_NUMBER() OVER (
                                    PARTITION BY date, link, title, text
                                ) AS _row_number
                            FROM read_parquet(?, union_by_name=true)
                        )
                        SELECT
                            date,
                            link,
                            title,
                            text,
                            TRY_CAST(date AS DATE) AS tanggal,
                            LENGTH(COALESCE(CAST(title AS VARCHAR), ''))::BIGINT
                                AS panjang_judul,
                            LENGTH(COALESCE(CAST(text AS VARCHAR), ''))::BIGINT
                                AS panjang_isi,
                            salinan
                        FROM ranked
                        WHERE _row_number = 1
                    ) TO {sql_string(temp_output)}
                    (FORMAT PARQUET, COMPRESSION ZSTD)
                """
                con.execute(copy_sql, [source_paths]).fetchall()

                output_schema = con.execute(
                    "DESCRIBE SELECT * FROM read_parquet(?)", [str(temp_output)]
                ).fetchall()
                output_columns = [row[0] for row in output_schema]
                expected_columns = [
                    "date", "link", "title", "text", "tanggal",
                    "panjang_judul", "panjang_isi", "salinan",
                ]
                if output_columns != expected_columns:
                    raise ValueError(
                        "Validasi skema output gagal: " + ", ".join(output_columns)
                    )

                result = con.execute(
                    """
                    SELECT
                        COUNT(*)::BIGINT AS output_rows,
                        COALESCE(SUM(salinan), 0)::BIGINT AS source_rows,
                        COUNT(*) FILTER (WHERE salinan > 1)::BIGINT AS duplicate_groups,
                        COALESCE(SUM(salinan - 1), 0)::BIGINT AS duplicates_removed,
                        COUNT(*) FILTER (WHERE tanggal IS NULL)::BIGINT AS invalid_dates,
                        MIN(tanggal) AS first_date,
                        MAX(tanggal) AS last_date
                    FROM read_parquet(?)
                    """,
                    [str(temp_output)],
                ).fetchone()

                summary = {
                    "source_directory": str(RAW_DIR),
                    "source_files": len(files),
                    "source_rows": result[1],
                    "output_rows": result[0],
                    "duplicate_groups": result[2],
                    "duplicates_removed": result[3],
                    "invalid_dates": result[4],
                    "first_date": str(result[5]) if result[5] is not None else None,
                    "last_date": str(result[6]) if result[6] is not None else None,
                    "columns": output_columns,
                    "compression": "ZSTD",
                    "memory_limit": "768MB",
                    "threads": 1,
                    "output_file": str(OUTPUT_FILE),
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
    summary = export()
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
