"""Reusable options for loading one or more Polars data sources."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from os import PathLike, fspath
from pathlib import PurePath
from types import MappingProxyType
from typing import Literal

import polars as pl

from ._io_constants import FILE_READERS, SCHEMA_READERS
from .types import (
    ConcatMethod, ReadSource, 
    is_array2d, is_excel_sheet_source, is_read_source
)


def _normalize_sources(sources: ReadSource | Iterable[ReadSource]) -> tuple[ReadSource, ...]:
    if isinstance(sources, (str, PathLike)) or callable(sources):
        return (sources,)
    if is_excel_sheet_source(sources):
        # A bare pair of file paths was already accepted as two sources.
        selection = sources[1]
        if (
            not isinstance(selection, str)
            or PurePath(selection).suffix.lower() not in FILE_READERS
        ):
            return (sources,)
    if is_array2d(sources) and sources:
        has_sheet_source = any(is_excel_sheet_source(item) for item in sources)
        has_array_sources = any(sources) and all(is_array2d(item) for item in sources)
        if not has_sheet_source and not has_array_sources:
            return (sources,)

    inputs: list[ReadSource] = []
    for source in sources:
        if not is_read_source(source):
            raise TypeError(f"Unsupported read source: {type(source).__name__}.")
        inputs.append(source)
    return tuple(inputs)


def _require_frame(result: object, context: str) -> pl.DataFrame:
    if not isinstance(result, pl.DataFrame):
        raise TypeError(
            f"{context} must return one Polars DataFrame, got {type(result).__name__}."
        )
    return result


@dataclass(frozen=True, slots=True)
class ReadOptions:
    """
    `@dataclass(frozen=True, slots=True)`
    
    Configure projection, schema overrides, concatenation, and initialization.

    - Columns are selected in the specified order from each frame before concatenation. 
        - i.e. `df.select(self.columns)`
        - `None` keeps all columns. 
        - For arrays, `columns` also names the input columns unless `array_columns` is supplied. 
    - Schema overrides are applied during parsing where supported and as strict casts
    otherwise.
    - `initialize` runs once on the combined frame.
    """

    columns: Sequence[str] | None = None
    schema_overrides: Mapping[str, pl.DataType | type[pl.DataType]] | None = None
    initialize: Callable[[pl.DataFrame], pl.DataFrame] | None = None
    concat_how: ConcatMethod = "vertical"
    array_columns: Sequence[str] | None = None
    array_orient: Literal["row", "col"] = "row"

    def __post_init__(self) -> None:
        if isinstance(self.columns, str):
            raise TypeError("columns must be a sequence of names, not a string.")
        if self.columns is not None:
            object.__setattr__(self, "columns", tuple(self.columns))
        if isinstance(self.array_columns, str):
            raise TypeError("array_columns must be a sequence of names, not a string.")
        if self.array_columns is not None:
            object.__setattr__(self, "array_columns", tuple(self.array_columns))
        if self.array_orient not in ("row", "col"):
            raise ValueError("array_orient must be 'row' or 'col'.")
        if self.schema_overrides is not None:
            object.__setattr__(
                self, "schema_overrides", MappingProxyType(dict(self.schema_overrides))
            )

    @classmethod
    def from_schema_overrides(
        cls,
        schema_overrides: Mapping[str, pl.DataType | type[pl.DataType]] | pl.Schema | None = None,
        columns: Sequence[str] | None = None,
        initialize: Callable[[pl.DataFrame], pl.DataFrame] | None = None,
        *,
        concat_how: ConcatMethod = "vertical",
        array_columns: Sequence[str] | None = None,
        array_orient: Literal["row", "col"] = "row",
    ) -> "ReadOptions":
        """Use the override keys as the projection unless columns are supplied."""
        if columns is None and schema_overrides:
            columns = tuple(schema_overrides)
        return cls(
            columns, schema_overrides, initialize, concat_how,
            array_columns=array_columns, array_orient=array_orient,
        )

    def load(
        self, 
        sources: ReadSource | Iterable[ReadSource], 
        /, 
        **reader_options: object
    ) -> pl.DataFrame:
        """Load paths, named Excel sheets, arrays, or zero-argument readers.

        Pass a single source or an iterable of sources. Reader options only
        apply to file sources. Callables must return a DataFrame or a 2D array.
        """
        inputs = _normalize_sources(sources)
        if not inputs:
            raise ValueError("load() requires at least one source.")
        if "schema_overrides" in reader_options:
            raise TypeError("Set schema_overrides on ReadOptions, not load().")
        if reader_options and not any(
            isinstance(s, (str, PathLike)) or is_excel_sheet_source(s) for s in inputs
        ):
            raise TypeError("load() reader options require a path source.")

        frames = [
            frame for source in inputs for frame in self._load_source(source, reader_options)
        ]
        frame = frames[0] if len(frames) == 1 else pl.concat(frames, how=self.concat_how)
        if self.initialize is not None:
            frame = _require_frame(self.initialize(frame), "initialize")
        return frame

    def _load_source(
        self,
        source: ReadSource,
        reader_options: Mapping[str, object]
    ) -> Iterable[pl.DataFrame]:
        schema = self.schema_overrides
        sheet_names: list[str] | None = None
        if is_excel_sheet_source(source):
            source, selection = source
            sheet_names = [selection] if isinstance(selection, str) else list(selection)
            if not sheet_names or any(
                not isinstance(name, str) or not name for name in sheet_names
            ):
                raise ValueError("An Excel sheet source requires at least one non-empty sheet name.")
            if "sheet_name" in reader_options or "sheet_id" in reader_options:
                raise TypeError(
                    "An Excel sheet source supplies sheet names; omit sheet_name and sheet_id."
                )

        if isinstance(source, (str, PathLike)):
            path = fspath(source)
            suffix = PurePath(path).suffix.lower()
            reader = FILE_READERS.get(suffix)
            if reader is None:
                raise ValueError(
                    f"No reader for {path!r}; pass a zero-argument Polars reader instead."
                )
            options = dict(reader_options)
            if suffix == ".tsv":
                options.setdefault("separator", "\t")
            if schema and reader in SCHEMA_READERS:
                options["schema_overrides"] = dict(schema)
                schema = None
            if sheet_names is None:
                frames = (_require_frame(
                    reader(path, **options), 
                    f"Reader for {path!r}"
                ),)
            else:
                result = reader(path, sheet_name=sheet_names, **options)
                if not isinstance(result, dict):
                    raise TypeError(
                        f"Expected named sheets from {path!r}, got {type(result).__name__}."
                        )
                frames = (
                    _require_frame(result[name], f"Sheet {name!r} in {path!r}")
                    for name in sheet_names
                )
        else:
            value = source() if callable(source) else source
            if is_array2d(value):
                names = self.columns if self.array_columns is None else self.array_columns
                frames = (pl.DataFrame(value, schema=names, orient=self.array_orient),)
            else:
                frames = (_require_frame(
                    value, 
                    "Source callable" if callable(source) 
                    else "Source"
                ),)

        for frame in frames:
            if schema:
                frame = frame.cast(pl.Schema(schema))
            if self.columns is not None:
                frame = frame.select(self.columns)
            yield frame


def read(
    sources: ReadSource | Iterable[ReadSource],
    /,
    *,
    columns: Sequence[str] | None = None,
    schema_overrides: Mapping[str, pl.DataType | type[pl.DataType]] | None = None,
    initialize: Callable[[pl.DataFrame], pl.DataFrame] | None = None,
    concat_how: ConcatMethod = "vertical",
    array_columns: Sequence[str] | None = None,
    array_orient: Literal["row", "col"] = "row",
    **reader_options: object,
) -> pl.DataFrame:
    """Combine paths, named sheets, arrays, or zero-argument readers.

    Extra keyword arguments are forwarded to the Polars readers for paths.

    Pass a single source or an iterable of sources. Reader options only
    apply to file sources. Callables must return a DataFrame or a 2D array.
    """
    return ReadOptions(
        columns=columns,
        schema_overrides=schema_overrides,
        initialize=initialize,
        concat_how=concat_how,
        array_columns=array_columns,
        array_orient=array_orient,
    ).load(sources, **reader_options)
