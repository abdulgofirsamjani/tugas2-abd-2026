"""Raw Parquet discovery and DuckDB access for the Phase 3 dashboard."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import os
from pathlib import Path
from typing import Iterator

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
REQUIRED_COLUMNS = ("date", "link", "title", "text")
DATA_SOURCE_ENV = "INDONEWS_DATA_SOURCE"


@dataclass(frozen=True)
class RawDataset:
    """A local Parquet set or a DuckDB-readable remote Parquet source."""

    directory: Path | None
    parquet_files: tuple[Path, ...]
    revision: str
    columns: tuple[str, ...]
    source: str

    @property
    def remote(self) -> bool:
        return self.source.startswith("hf://")


def _parquet_files(directory: Path) -> tuple[Path, ...]:
    if not directory.is_dir():
        return ()
    return tuple(sorted(
        (path.resolve() for path in directory.rglob("*")
         if path.is_file() and path.suffix.casefold() == ".parquet"),
        key=lambda path: path.as_posix().casefold(),
    ))


def _connect(*, remote: bool = False) -> duckdb.DuckDBPyConnection:
    if not remote:
        return duckdb.connect(database=":memory:")
    extension_dir = PROJECT_ROOT / ".cache" / "duckdb_extensions"
    extension_dir.mkdir(parents=True, exist_ok=True)
    return duckdb.connect(
        database=":memory:",
        config={"extension_directory": str(extension_dir)},
    )


def resolve_raw_dataset(raw_dir: Path = RAW_DIR) -> RawDataset:
    """Use configured DuckDB ``hf://`` source, otherwise local raw Parquet."""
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
        with duckdb.connect(database=":memory:") as con:
            relation = con.read_parquet(
                [str(path) for path in parquet_files], union_by_name=True
            )
            columns = tuple(relation.columns)
    except duckdb.Error as exc:
        raise ValueError(f"Raw Dataset tidak dapat dibaca sebagai Parquet: {exc}") from exc

    missing = [column for column in REQUIRED_COLUMNS if column not in columns]
    if missing:
        raise ValueError(
            "Raw Dataset harus memiliki kolom date, link, title, dan text; "
            f"kolom yang hilang: {', '.join(missing)}."
        )

    fingerprint = hashlib.sha256()
    for path in parquet_files:
        stat = path.stat()
        fingerprint.update(path.relative_to(directory).as_posix().encode("utf-8"))
        fingerprint.update(f"\0{stat.st_size}\0{stat.st_mtime_ns}\n".encode("ascii"))

    return RawDataset(
        directory=directory,
        parquet_files=parquet_files,
        revision=f"raw-{fingerprint.hexdigest()[:16]}",
        columns=columns,
        source=str(directory),
    )


def _resolve_remote_dataset(source: str) -> RawDataset:
    """Inspect the remote Parquet schema without downloading dataset files."""
    try:
        with _connect(remote=True) as con:
            relation = con.read_parquet(source, union_by_name=True)
            columns = tuple(relation.columns)
    except duckdb.Error as exc:
        raise ValueError(f"Sumber Parquet DuckDB tidak dapat dibaca ({source}): {exc}") from exc

    missing = [column for column in REQUIRED_COLUMNS if column not in columns]
    if missing:
        raise ValueError(
            "Sumber Parquet harus memiliki kolom date, link, title, dan text; "
            f"kolom yang hilang: {', '.join(missing)}."
        )

    fingerprint = hashlib.sha256(source.encode("utf-8")).hexdigest()[:16]
    return RawDataset(
        directory=None,
        parquet_files=(),
        revision=f"hf-{fingerprint}",
        columns=columns,
        source=source,
    )


@contextmanager
def open_raw_dataset(dataset: RawDataset) -> Iterator[duckdb.DuckDBPyConnection]:
    """Open raw Parquet files as a normalized DuckDB view named ``artikel``."""
    if not dataset.remote and not dataset.parquet_files:
        raise FileNotFoundError(f"Raw Dataset tidak berisi Parquet: {dataset.directory}")

    con = _connect(remote=dataset.remote)
    try:
        source = dataset.source if dataset.remote else [str(path) for path in dataset.parquet_files]
        con.sql(
            """
            SELECT
                TRY_CAST(date AS DATE) AS tanggal,
                CAST(link AS VARCHAR) AS link,
                CAST(title AS VARCHAR) AS title,
                CAST(text AS VARCHAR) AS text,
                LENGTH(COALESCE(CAST(title AS VARCHAR), '')) AS panjang_judul,
                LENGTH(COALESCE(CAST(text AS VARCHAR), '')) AS panjang_isi,
                CAST(filename AS VARCHAR) AS _source_file
            FROM read_parquet(?, union_by_name=true)
            """,
            params=[source],
        ).create_view("artikel")
        yield con
    finally:
        con.close()
