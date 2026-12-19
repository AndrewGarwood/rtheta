"""Reusable options for loading one or more Polars data sources."""

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from os import PathLike, fspath
from pathlib import PurePath
from types import MappingProxyType

import polars as pl

from rtheta.types import ConcatMethod, ReadSource


_FILE_READERS: dict[str, Callable[..., object]] = {
    ".csv": pl.read_csv,
    ".tsv": pl.read_csv,
    **dict.fromkeys((".xls", ".xlsx", ".xlsb", ".xlsm"), pl.read_excel),
    ".ods": pl.read_ods,
    ".parquet": pl.read_parquet,
    **dict.fromkeys((".arrow", ".feather", ".ipc"), pl.read_ipc),
    ".avro": pl.read_avro,
    ".json": pl.read_json,
    ".jsonl": pl.read_ndjson,
    ".ndjson": pl.read_ndjson,
}
_SCHEMA_READERS = (pl.read_csv, pl.read_excel, pl.read_ods, pl.read_json, pl.read_ndjson)


def _require_frame(result: object, context: str) -> pl.DataFrame:
    if not isinstance(result, pl.DataFrame):
        raise TypeError(
            f"{context} must return one Polars DataFrame, got {type(result).__name__}."
        )
    return result


@dataclass(frozen=True, slots=True)
class ReadOptions:
    """Configure projection, schema overrides, concatenation, and initialization.

    Columns are selected in the specified order from each frame before
    concatenation. ``None`` keeps all columns. Schema overrides are applied
    during parsing where supported and as strict casts otherwise.
    ``initialize`` runs once on the combined frame.
    """

    columns: Sequence[str] | None = None
    schema_overrides: Mapping[str, pl.DataType | type[pl.DataType]] | None = None
    initialize: Callable[[pl.DataFrame], pl.DataFrame] | None = None
    concat_how: ConcatMethod = "vertical"

    def __post_init__(self) -> None:
        if isinstance(self.columns, str):
            raise TypeError("columns must be a sequence of names, not a string.")
        if self.columns is not None:
            object.__setattr__(self, "columns", tuple(self.columns))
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
    ) -> "ReadOptions":
        """Use the override keys as the projection unless columns are supplied."""
        if columns is None and schema_overrides:
            columns = tuple(schema_overrides)
        return cls(columns, schema_overrides, initialize, concat_how)

    def load(
        self, 
        sources: ReadSource | Iterable[ReadSource], 
        /, 
        **reader_options: object
    ) -> pl.DataFrame:
        """Load a path or zero-argument reader, or an iterable of either.

        Paths are dispatched by suffix. Reader options are forwarded to each
        path's Polars reader. Bind arguments on callables directly; they must
        return a single eager DataFrame rather than worksheets or batches.
        """
        if isinstance(sources, (str, PathLike)) or callable(sources):
            sources = (sources,)
        else:
            sources = tuple(sources)

        if not sources:
            raise ValueError("load() requires at least one source.")
        if "schema_overrides" in reader_options:
            raise TypeError("Set schema_overrides on ReadOptions, not load().")
        if reader_options and not any(isinstance(s, (str, PathLike)) for s in sources):
            raise TypeError("load() reader options require a path source.")

        frames = [self._load_one(source, reader_options) for source in sources]
        frame = frames[0] if len(frames) == 1 else pl.concat(frames, how=self.concat_how)
        if self.initialize is not None:
            frame = _require_frame(self.initialize(frame), "initialize")
        return frame

    def _load_one(
        self, 
        source: ReadSource, 
        reader_options: Mapping[str, object]
    ) -> pl.DataFrame:
        schema = self.schema_overrides
        if isinstance(source, (str, PathLike)):
            path = fspath(source)
            suffix = PurePath(path).suffix.lower()
            reader = _FILE_READERS.get(suffix)
            if reader is None:
                raise ValueError(
                    f"No reader for {path!r}; pass a zero-argument Polars reader instead."
                )
            options = dict(reader_options)
            if suffix == ".tsv":
                options.setdefault("separator", "\t")
            if schema and reader in _SCHEMA_READERS:
                options["schema_overrides"] = dict(schema)
                schema = None
            frame = _require_frame(reader(path, **options), f"Reader for {path!r}")
        else:
            frame = _require_frame(source(), "Source callable")

        if schema:
            frame = frame.cast(pl.Schema(schema))
        if self.columns is not None:
            frame = frame.select(self.columns)
        return frame


def read(
    sources: ReadSource | Iterable[ReadSource],
    /,
    *,
    columns: Sequence[str] | None = None,
    schema_overrides: Mapping[str, pl.DataType | type[pl.DataType]] | None = None,
    initialize: Callable[[pl.DataFrame], pl.DataFrame] | None = None,
    concat_how: ConcatMethod = "vertical",
    **reader_options: object,
) -> pl.DataFrame:
    """Load and combine paths or zero-argument readers into one DataFrame.

    Extra keyword arguments are forwarded to the Polars readers for paths.
    """
    return ReadOptions(
        columns=columns,
        schema_overrides=schema_overrides,
        initialize=initialize,
        concat_how=concat_how,
    ).load(sources, **reader_options)
