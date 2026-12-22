# Reading Polars DataFrames

Use `rtheta.read()` to load a source or combine several into one DataFrame:

```python
import polars as pl
import rtheta

frame = rtheta.read(
    ["january.csv", "february.tsv"],
    columns=["sku", "quantity"],
    schema_overrides={"sku": pl.String},
)
```

`ReadOptions` applies reusable settings to a single source or an iterable of
sources. Paths are read individually in the supplied order, so one load can
combine different file formats.

```python
import polars as pl

from rtheta import ReadOptions

sales = ReadOptions(
    columns=["sku", "quantity"],
    schema_overrides={"sku": pl.String},
    concat_how="vertical_relaxed",
)

frame = sales.load(["january.csv", "february.tsv"])
```

Paths are matched case-insensitively by suffix: CSV, TSV, Excel (`.xls`,
`.xlsx`, `.xlsb`, `.xlsm`), ODS, Parquet, Arrow IPC (`.arrow`, `.feather`,
`.ipc`), Avro, JSON, and NDJSON (`.ndjson`, `.jsonl`). Install `fastexcel`
separately for the default Excel and ODS readers. Extra keyword arguments to
`load()` go to each path's reader, for example
`sales.load("march.xlsx", sheet_name="Sales")`.

## Selected Excel sheets

Pass `(path, sheet_name)` or `(path, sheet_names)` to select one or more
worksheets. Selected sheets are combined in the order you supply, not the
order they appear in the workbook. Use tuples inside a list to mix workbook
selections with other sources:

```python
frame = sales.load([
    ("march.xlsx", ["West", "East"]),
    ("april.xlsx", "Sales"),
    "may.csv",
])
```

Don't pass `sheet_name` or `sheet_id` as reader options when using these
tuples. Put a tuple inside a list if a sheet name looks like a supported data
file (for example, `Archive.csv`); a bare pair of file paths is read as two
separate sources.

## In-memory arrays

Pass a 2D sequence of rows or a zero-argument callable that returns one.
For an array, `columns` can name every input column in order. Supply
`array_columns` separately only when you want `columns` to select a subset
or reorder the input. If you omit both, Polars generates names such as
`column_0`. Use `array_orient="col"` if the outer sequence contains columns
instead of rows.

```python
frame = rtheta.read(
    [("003", 9), ("004", 2)],
    columns=["sku", "quantity"],
)

frame = rtheta.read(
    lambda: [("003", "004"), (9, 2)],
    columns=["sku", "quantity"],
    array_orient="col",
)
```

A 2D sequence is one array; a sequence of 2D arrays is read as multiple
sources. If your cells are themselves sequences and the shape is ambiguous,
return the array from a callable to force it to be treated as one source.
A bare empty list still means no sources; a callable returning an empty
sequence can produce an empty frame.

## Custom readers and shared options

For streams, database queries, per-source reader arguments, or paths without a
recognized suffix, pass a zero-argument callable that returns one eager
DataFrame. A callable can be used alone or alongside paths:

```python
from functools import partial
from io import BytesIO

read_extra = partial(
    pl.read_csv,
    BytesIO(b"sku,quantity\n003,9\n"),
    schema_overrides={"sku": pl.String},
)
frame = sales.load(["april.parquet", read_extra])
```

Schema overrides are passed to readers that support them; arrays, callable
sources, and other readers are cast after construction. Bind parsing options
on the callable when the parser needs them (for example, to preserve leading
zeroes in a CSV).
Each frame is then projected in `columns` order, and multiple frames are
combined with `pl.concat` (`vertical` by default). Omit `columns` to keep all
columns, or use `ReadOptions.from_schema_overrides(...)` to use the override
keys as `columns` by default. An optional `initialize` function runs once on
the final frame, without changing the options for later loads.
