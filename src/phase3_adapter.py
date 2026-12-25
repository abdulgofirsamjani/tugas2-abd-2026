"""Raw Parquet discovery and DuckDB access for the Phase 3 dashboard."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
import tempfile
from typing import Iterator

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DASHBOARD_FILE = PROCESSED_DIR / "indonesian_news_dashboard.parquet"
VALIDATION_DASHBOARD_FILE = PROCESSED_DIR / "validation_dashboard.json"
PROCESSED_TEXT_FILE = PROCESSED_DIR / "indonesian_news_processed.parquet"
REQUIRED_COLUMNS = ("date", "link", "title", "text")
DASHBOARD_COLUMNS = ("date", "link", "title", "title_chars", "body_chars", "domain")
DATA_SOURCE_ENV = "INDONEWS_DATA_SOURCE"


@dataclass(frozen=True)
class RawDataset:
    """A local Parquet set or a DuckDB-readable remote Parquet source."""

    directory: Path | None
    parquet_files: tuple[Path, ...]
    revision: str
    columns: tuple[str, ...]
    source: str
    dashboard: bool = False
    text_source: str | None = None
    validation_file: Path | None = None

    @property
    def remote(self) -> bool:
        return self.source.startswith("hf://")

    @property
    def has_text_source(self) -> bool:
        return self.text_source is not None if self.dashboard else "text" in self.columns


def _parquet_files(directory: Path) -> tuple[Path, ...]:
    if not directory.is_dir():
        return ()
    return tuple(sorted(
        (path.resolve() for path in directory.rglob("*")
         if path.is_file() and path.suffix.casefold() == ".parquet"),
        key=lambda path: path.as_posix().casefold(),
    ))


def _sql_literal(value: str | Path) -> str:
    return "'" + str(value).replace("'", "''") + "'"


def _is_dashboard_source(source: str | Path, columns: tuple[str, ...]) -> bool:
    name_matches = "indonesian_news_dashboard.parquet" in str(source).casefold()
    return name_matches or set(DASHBOARD_COLUMNS).issubset(columns)


def _connect(*, remote: bool = False) -> duckdb.DuckDBPyConnection:
    config = None
    if remote:
        extension_dir = PROJECT_ROOT / ".cache" / "duckdb_extensions"
        extension_dir.mkdir(parents=True, exist_ok=True)
        config = {"extension_directory": str(extension_dir)}
    con = duckdb.connect(database=":memory:", config=config or {})
    temp_dir = (
        Path("/tmp/duckdb_tmp") if os.name == "posix"
        else Path(tempfile.gettempdir()) / "duckdb_tmp"
    )
    temp_dir.mkdir(parents=True, exist_ok=True)
    con.execute("SET threads=1")
    con.execute("SET memory_limit='1.5GB'")
    con.execute("SET preserve_insertion_order=false")
    con.execute(f"SET temp_directory={_sql_literal(temp_dir)}")
    return con


def resolve_raw_dataset(raw_dir: Path = RAW_DIR) -> RawDataset:
    """Prefer the light dashboard artifact, then configured or local Parquet."""
    standard_local = Path(raw_dir).resolve() == RAW_DIR.resolve()
    if standard_local and DASHBOARD_FILE.is_file():
        return _resolve_dashboard_file(DASHBOARD_FILE)

    remote_source = os.environ.get(DATA_SOURCE_ENV, "").strip()
    if remote_source:
        if not remote_source.startswith("hf://"):
            raise ValueError(f"{DATA_SOURCE_ENV} harus berisi URL hf:// ke berkas Parquet.")
        return _resolve_remote_dataset(remote_source)

    directory = Path(raw_dir).resolve()
    parquet_files = _parquet_files(directory)
    if not parquet_files:
        raise FileNotFoundError(
            f"Tidak ada file Parquet di {directory} atau subfoldernya. "
            f"Letakkan file di data/raw/data_files/ atau atur {DATA_SOURCE_ENV} "
            "ke URL hf://datasets/.../*.parquet."
        )

    try:
        with _connect() as con:
            relation = con.read_parquet(
                [str(path) for path in parquet_files], union_by_name=True
            )
            columns = tuple(relation.columns)
    except duckdb.Error as exc:
        raise ValueError(f"Raw Dataset tidak dapat dibaca sebagai Parquet: {exc}") from exc

    dashboard = _is_dashboard_source(
        parquet_files[0] if len(parquet_files) == 1 else directory, columns
    )
    required = DASHBOARD_COLUMNS if dashboard else REQUIRED_COLUMNS
    missing = [column for column in required if column not in columns]
    if missing:
        raise ValueError(
            "Sumber Parquet tidak cocok dengan skema raw/full atau dashboard; "
            f"kolom yang hilang: {', '.join(missing)}."
        )

    fingerprint = hashlib.sha256()
    for path in parquet_files:
        stat = path.stat()
        fingerprint.update(path.relative_to(directory).as_posix().encode("utf-8"))
        fingerprint.update(f"\0{stat.st_size}\0{stat.st_mtime_ns}\n".encode("ascii"))

    validation_file = None
    if dashboard:
        validation_file = (
            VALIDATION_DASHBOARD_FILE
            if VALIDATION_DASHBOARD_FILE.is_file()
            else directory / "validation_dashboard.json"
        )
        if not validation_file.is_file():
            raise FileNotFoundError(
                f"Snapshot dashboard memerlukan validation_dashboard.json di {directory}."
            )

    return RawDataset(
        directory=directory,
        parquet_files=parquet_files,
        revision=f"raw-{fingerprint.hexdigest()[:16]}",
        columns=columns,
        source=str(directory),
        dashboard=dashboard,
        text_source=(
            str(PROCESSED_TEXT_FILE.resolve())
            if dashboard and PROCESSED_TEXT_FILE.is_file()
            else None
        ),
        validation_file=validation_file,
    )


def _resolve_dashboard_file(path: Path) -> RawDataset:
    if not VALIDATION_DASHBOARD_FILE.is_file():
        raise FileNotFoundError(
            f"Snapshot dashboard tersedia tetapi validasinya tidak ditemukan: "
            f"{VALIDATION_DASHBOARD_FILE}"
        )
    with _connect() as con:
        columns = tuple(
            row[0] for row in con.execute(
                "DESCRIBE SELECT * FROM read_parquet(?)", [str(path)]
            ).fetchall()
        )
    missing = [column for column in DASHBOARD_COLUMNS if column not in columns]
    if missing:
        raise ValueError(
            "Snapshot dashboard kehilangan kolom: " + ", ".join(missing)
        )
    stat = path.stat()
    revision_data = f"{path.resolve()}\0{stat.st_size}\0{stat.st_mtime_ns}"
    revision = "dashboard-" + hashlib.sha256(revision_data.encode()).hexdigest()[:16]
    return RawDataset(
        directory=path.parent.resolve(),
        parquet_files=(path.resolve(),),
        revision=revision,
        columns=columns,
        source=str(path.resolve()),
        dashboard=True,
        text_source=str(PROCESSED_TEXT_FILE.resolve()) if PROCESSED_TEXT_FILE.is_file() else None,
        validation_file=VALIDATION_DASHBOARD_FILE,
    )


def _resolve_remote_dataset(source: str) -> RawDataset:
    """Inspect the remote Parquet schema without downloading dataset files."""
    try:
        with _connect(remote=True) as con:
            relation = con.read_parquet(source, union_by_name=True)
            columns = tuple(relation.columns)
    except duckdb.Error as exc:
        raise ValueError(f"Sumber Parquet DuckDB tidak dapat dibaca ({source}): {exc}") from exc

    dashboard = _is_dashboard_source(source, columns)
    required = DASHBOARD_COLUMNS if dashboard else REQUIRED_COLUMNS
    missing = [column for column in required if column not in columns]
    if missing:
        raise ValueError(
            "Sumber Parquet tidak cocok dengan skema raw/full atau dashboard; "
            f"kolom yang hilang: {', '.join(missing)}."
        )

    fingerprint = hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
    validation_file = VALIDATION_DASHBOARD_FILE if VALIDATION_DASHBOARD_FILE.is_file() else None
    if dashboard and validation_file is None:
        raise FileNotFoundError(
            f"Snapshot remote dashboard memerlukan {VALIDATION_DASHBOARD_FILE}."
        )
    return RawDataset(
        directory=None,
        parquet_files=(),
        revision=f"hf-{fingerprint}",
        columns=columns,
        source=source,
        dashboard=dashboard,
        text_source=(source if "text" in columns else None),
        validation_file=validation_file if dashboard else None,
    )


@contextmanager
def open_raw_dataset(
    dataset: RawDataset, *, include_text: bool = False
) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open raw Parquet files as a normalized DuckDB view named ``artikel``."""
    if not dataset.remote and not dataset.parquet_files:
        raise FileNotFoundError(f"Raw Dataset tidak berisi Parquet: {dataset.directory}")
    if dataset.dashboard and include_text and not dataset.text_source:
        raise ValueError(
            "Pencarian pada isi berita memerlukan processed Parquet; "
            "snapshot deployment hanya menyimpan panjang isi."
        )

    con = _connect(remote=dataset.remote)
    try:
        if dataset.dashboard and include_text:
            source = dataset.text_source
            dashboard = False
        elif dataset.dashboard:
            source = dataset.source if dataset.remote else [str(path) for path in dataset.parquet_files]
            dashboard = True
        else:
            source = dataset.source if dataset.remote else [str(path) for path in dataset.parquet_files]
            dashboard = False
        if isinstance(source, list):
            source_expression = "[" + ", ".join(_sql_literal(item) for item in source) + "]"
        else:
            source_expression = _sql_literal(source)

        if dashboard:
            sql = f"""
                SELECT
                    TRY_CAST(date AS DATE) AS tanggal,
                    CAST(link AS VARCHAR) AS link,
                    CAST(title AS VARCHAR) AS title,
                    title_chars::BIGINT AS panjang_judul,
                    body_chars::BIGINT AS panjang_isi,
                    CAST(domain AS VARCHAR) AS domain,
                    CAST(filename AS VARCHAR) AS _source_file
                FROM read_parquet({source_expression}, union_by_name=true)
            """
        else:
            sql = f"""
                SELECT
                    TRY_CAST(date AS DATE) AS tanggal,
                    CAST(link AS VARCHAR) AS link,
                    CAST(title AS VARCHAR) AS title,
                    CAST(text AS VARCHAR) AS text,
                    LENGTH(COALESCE(CAST(title AS VARCHAR), '')) AS panjang_judul,
                    LENGTH(COALESCE(CAST(text AS VARCHAR), '')) AS panjang_isi,
                    REGEXP_REPLACE(
                        REGEXP_EXTRACT(LOWER(COALESCE(link, '')),
                                       '^https?://([^/:?#]+)', 1),
                        '^www[.]', ''
                    ) AS domain,
                    CAST(filename AS VARCHAR) AS _source_file
                FROM read_parquet({source_expression}, union_by_name=true)
            """
        con.execute(f"CREATE TEMP VIEW artikel AS {sql}")
        yield con
    finally:
        con.close()
