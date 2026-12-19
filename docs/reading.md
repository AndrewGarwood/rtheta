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

Schema overrides are passed to readers that support them; callable sources and
other readers are cast after reading. Bind parsing options on the callable
when the parser needs them (for example, to preserve leading zeroes in a CSV).
Each frame is then projected in `columns` order, and multiple frames are
combined with `pl.concat` (`vertical` by default). Omit `columns` to keep all
columns, or use `ReadOptions.from_schema_overrides(...)` to select the override
keys by default. An optional `initialize` function runs once on the final
frame, without changing the options for later loads.
