# Writing Polars DataFrames

Use `rtheta.write(frame, destination)` to write one DataFrame and return its
path. For a named Excel table, pass `sheetname` and `tablename` directly:

```python
import rtheta

path = rtheta.write(frame, "excess.xlsx", sheetname="Summary", tablename="ExcessData")
```

`WriteOptions` stores reusable export settings. Pass the DataFrame and
destination to `write()`. The destination's parent directory must exist.
An existing file is kept unless `overwrite=True` is supplied.

## Excel tables

Writing to `.xlsx` creates a structured Excel table. `sheetname` names the
worksheet; `tablename` names the table itself. To use it as a pivot source,
pass the same name to `TableSource(tablename=...)` or retrieve it with
`workbook.Worksheets("Summary").ListObjects("ExcessData")` through Excel COM.

```python
import polars as pl

from rtheta import WriteOptions

summary = pl.DataFrame({"sku": ["001", "002"], "quantity": [12, 5]})
options = WriteOptions(
    sheetname="Summary",
    tablename="ExcessData",
    column_formats={"quantity": "#,##0"},
    header_format={"bold": True},
)
options.write(summary, "excess.xlsx")
```

To write multiple sheets in one workbook, pass `(frame, options)` pairs in
worksheet order. Omitted worksheet and table names are generated as `Sheet1`,
`Sheet2`, and `Frame0`, `Frame1`, respectively, skipping names already in use.
Explicit names must be distinct within the workbook, ignoring case.

```python
detail = pl.DataFrame({"sku": ["001", "001"], "quantity": [5, 7]})
WriteOptions.write_workbook(
    "excess-with-detail.xlsx",
    [
        (summary, options),
        (detail, WriteOptions(sheetname="Detail", tablename="ExcessDetail")),
    ],
)
```

These methods accept additional Polars Excel writer options such as
`table_style`, `autofit`, and `freeze_panes`. For `write_workbook()`, these
apply to all sheets. Columns autofit and the first row is frozen unless
overridden. Excel export requires at least one column.

## Other formats

`WriteOptions().write(frame, path)` also supports CSV, TSV (including `.txt`),
Parquet, Arrow IPC (`.arrow`, `.feather`, `.ipc`), Avro, JSON, and NDJSON
(`.ndjson`, `.jsonl`). Additional keyword arguments go to the corresponding
Polars writer, for example `WriteOptions().write(frame, "data.csv", separator=";")`.

## Testing with desktop Excel

On Windows with Excel and `pywin32` installed, set `RTHETA_TEST_EXCEL_COM=1`
to run the optional integration test. It reopens the saved workbook, looks
up the named `ListObject`, and creates a pivot table from it.

```powershell
$env:RTHETA_TEST_EXCEL_COM = "1"
python -m unittest discover -s tests -p test_write_options.py -v
```
