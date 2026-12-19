"""Reusable options for exporting Polars DataFrames."""

from __future__ import annotations

from collections.abc import Callable, Generator, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import count
from os import PathLike, name as os_name
from pathlib import Path
from re import ASCII, IGNORECASE, fullmatch
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import TYPE_CHECKING, Any
from warnings import catch_warnings, filterwarnings

import polars as pl
from xlsxwriter import Workbook
from xlsxwriter.utility import xl_cell_to_rowcol

if TYPE_CHECKING:
    from polars._typing import ColumnFormatDict


_TAB_SEPARATED = {".tsv", ".txt"}
_FILE_WRITERS: dict[str, Callable[..., object]] = {
    **dict.fromkeys((".csv", ".tsv", ".txt"), pl.DataFrame.write_csv),
    ".parquet": pl.DataFrame.write_parquet,
    **dict.fromkeys((".arrow", ".feather", ".ipc"), pl.DataFrame.write_ipc),
    ".avro": pl.DataFrame.write_avro,
    ".json": pl.DataFrame.write_json,
    ".jsonl": pl.DataFrame.write_ndjson,
    ".ndjson": pl.DataFrame.write_ndjson,
}


def _validate_tablename(name: str) -> None:
    if not name or len(name.encode("utf-16-le")) > 510:
        raise ValueError("An Excel table name must contain 1 to 255 characters.")

    # XlsxWriter does not reject every cell reference that Excel rejects.
    is_reference = False
    if fullmatch(r"[a-z]{1,3}[0-9]+", name, IGNORECASE | ASCII):
        row, col = xl_cell_to_rowcol(name.upper())
        is_reference = 0 <= row < 1_048_576 and 0 <= col < 16_384
    elif match := fullmatch(r"R([0-9]+)?C([0-9]+)?", name, IGNORECASE | ASCII):
        is_reference = (
            1 <= int(match[1] or "1") <= 1_048_576
            and 1 <= int(match[2] or "1") <= 16_384
        )
    if is_reference:
        raise ValueError(f"Excel table name {name!r} cannot be a cell reference.")


def _unique_names(
    names: Iterable[str | None], prefix: str, start: int
) -> Iterator[str]:
    names = tuple(names)
    reserved: set[str] = set()
    for name in names:
        if name is not None:
            if name.casefold() in reserved:
                raise ValueError(f"Duplicate Excel name: {name!r}.")
            reserved.add(name.casefold())

    numbers = count(start)
    for name in names:
        if name is None:
            name = f"{prefix}{next(numbers)}"
            while name.casefold() in reserved:
                name = f"{prefix}{next(numbers)}"
        yield name


@contextmanager
def _staged_path(path: Path, overwrite: bool) -> Generator[Path, None, None]:
    if not overwrite and (path.exists() or path.is_symlink()):
        raise FileExistsError(f"Output already exists: {path}")
    with TemporaryDirectory(dir=path.parent) as directory:
        staged = Path(directory) / path.name
        yield staged
        if overwrite:
            staged.replace(path)
        elif os_name == "nt":
            staged.rename(path)
        else:
            # POSIX rename can overwrite an output created by another writer.
            path.hardlink_to(staged)


@dataclass(frozen=True, slots=True, kw_only=True)
class WriteOptions:
    """Configure a reusable export without storing or modifying the DataFrame."""

    sheetname: str | None = None
    tablename: str | None = None
    column_formats: Mapping[str, str] | None = None
    header_format: Mapping[str, object] | None = None

    def __post_init__(self) -> None:
        if self.sheetname == "":
            raise ValueError("An Excel worksheet name cannot be empty.")
        if self.tablename is not None:
            _validate_tablename(self.tablename)
        if self.column_formats is not None:
            object.__setattr__(
                self, "column_formats", MappingProxyType(dict(self.column_formats))
            )
        if self.header_format is not None:
            object.__setattr__(
                self, "header_format", MappingProxyType(dict(self.header_format))
            )

    def write(
        self,
        frame: pl.DataFrame,
        destination: str | PathLike[str],
        /,
        *,
        overwrite: bool = False,
        **writer_options: Any,
    ) -> Path:
        """Write one frame using the writer matching the destination suffix."""
        path = Path(destination)
        suffix = path.suffix.lower()
        if suffix == ".xlsx":
            return self.write_workbook(
                path, [(frame, self)], overwrite=overwrite, **writer_options
            )

        writer = _FILE_WRITERS.get(suffix)
        if writer is None:
            raise ValueError(f"No DataFrame writer for {path.name!r}.")
        if any(
            value is not None
            for value in (
                self.sheetname, self.tablename, self.column_formats, self.header_format
            )
        ):
            raise ValueError("Worksheet, table, and cell format settings require an .xlsx file.")
        if suffix == ".parquet" and writer_options.get("partition_by") is not None:
            raise ValueError("WriteOptions writes a single file; use Polars for partitioned output.")
        if suffix in _TAB_SEPARATED:
            writer_options.setdefault("separator", "\t")

        with _staged_path(path, overwrite) as staged:
            writer(frame, staged, **writer_options)
        return path

    @staticmethod
    def write_workbook(
        destination: str | PathLike[str],
        sheets: Iterable[tuple[pl.DataFrame, WriteOptions]],
        /,
        *,
        overwrite: bool = False,
        remove_timezone: bool=True,
        strings_to_formulas: bool=False,
        nan_inf_to_errors: bool=True,
        use_zip64: bool=False,
        **writer_options: Any,
    ) -> Path:
        """Write one structured table per worksheet, in the supplied order."""
        path = Path(destination)
        if path.suffix.lower() != ".xlsx":
            raise ValueError("write_workbook() requires an .xlsx destination.")
        entries = tuple(sheets)
        if not entries:
            raise ValueError("write_workbook() requires at least one worksheet.")
        reserved = writer_options.keys() & {
            "workbook", "worksheet", "sheetname", "tablename", "column_formats", "header_format"
        }
        if reserved:
            names = ", ".join(sorted(reserved))
            raise TypeError(f"Set worksheet and table options on WriteOptions: {names}.")

        writer_options.setdefault("autofit", True)
        writer_options.setdefault("freeze_panes", (1, 0))
        # use_zip64 = writer_options.pop("use_zip64", False)
        # remove_timezone = writer_options.pop("remove_timezone", True)
        sheetnames = _unique_names((options.sheetname for _, options in entries), "Sheet", 1)
        tablenames = _unique_names((options.tablename for _, options in entries), "Frame", 0)
        with _staged_path(path, overwrite) as staged, Workbook(
            staged,
            {
                "remove_timezone": remove_timezone,
                "strings_to_formulas": strings_to_formulas,
                "nan_inf_to_errors": nan_inf_to_errors,
                "use_zip64": use_zip64,
            },
        ) as workbook:
            for (frame, options), sheetname, tablename in zip(
                entries, sheetnames, tablenames, strict=True
            ):
                worksheet = workbook.add_worksheet(sheetname)
                column_formats: ColumnFormatDict = {
                    column: fmt for column, fmt in (options.column_formats or {}).items()
                }
                with catch_warnings():
                    filterwarnings("error", category=UserWarning, module=r"^xlsxwriter\.worksheet$")
                    try:
                        frame.write_excel(
                            workbook,
                            worksheet,
                            table_name=tablename,
                            column_formats=column_formats,
                            header_format=dict(options.header_format or {}),
                            **writer_options,
                        )
                    except UserWarning as error:
                        raise ValueError(f"Cannot create Excel table {tablename!r}: {error}") from error
                # Polars does not check whether XlsxWriter added the table.
                if not any(table["name"] == tablename for table in worksheet.tables):
                    raise ValueError(f"Could not create Excel table {tablename!r} on {sheetname!r}.")
        return path


def write(
    frame: pl.DataFrame,
    destination: str | PathLike[str],
    /,
    *,
    overwrite: bool = False,
    sheetname: str | None = None,
    tablename: str | None = None,
    column_formats: Mapping[str, str] | None = None,
    header_format: Mapping[str, object] | None = None,
    **writer_options: Any,
) -> Path:
    """Write one DataFrame by destination suffix and return its path.

    Extra keyword arguments are passed to the selected writer.
    """
    return WriteOptions(
        sheetname=sheetname,
        tablename=tablename,
        column_formats=column_formats,
        header_format=header_format,
    ).write(frame, destination, overwrite=overwrite, **writer_options)