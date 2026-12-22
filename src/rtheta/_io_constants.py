"""Format dispatch tables for DataFrame readers."""

from collections.abc import Callable

import polars as pl


EXCEL_SUFFIXES = (".xls", ".xlsx", ".xlsb", ".xlsm")
EXCEL_MAX_COLUMN_INDEX = 16_384
EXCEL_MAX_ROW_INDEX = 1_048_576
TAB_SEPARATED = {".tsv", ".txt"}


FILE_READERS: dict[str, Callable[..., object]] = {
    ".csv": pl.read_csv,
    ".tsv": pl.read_csv,
    **dict.fromkeys(EXCEL_SUFFIXES, pl.read_excel),
    ".ods": pl.read_ods,
    ".parquet": pl.read_parquet,
    **dict.fromkeys((".arrow", ".feather", ".ipc"), pl.read_ipc),
    ".avro": pl.read_avro,
    ".json": pl.read_json,
    ".jsonl": pl.read_ndjson,
    ".ndjson": pl.read_ndjson,
}

SCHEMA_READERS = (pl.read_csv, pl.read_excel, pl.read_ods, pl.read_json, pl.read_ndjson)


FILE_WRITERS: dict[str, Callable[..., object]] = {
    **dict.fromkeys((".csv", ".tsv", ".txt"), pl.DataFrame.write_csv),
    ".parquet": pl.DataFrame.write_parquet,
    **dict.fromkeys((".arrow", ".feather", ".ipc"), pl.DataFrame.write_ipc),
    ".avro": pl.DataFrame.write_avro,
    ".json": pl.DataFrame.write_json,
    ".jsonl": pl.DataFrame.write_ndjson,
    ".ndjson": pl.DataFrame.write_ndjson,
}
DEFAULT_HEADER_FORMAT = {
    "bold": True,
    "align": "center",
    "bottom": 1,
    "text_wrap": True,
}
