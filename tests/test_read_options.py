from functools import partial
from importlib.util import find_spec
from pathlib import Path
from sqlite3 import connect
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

import polars as pl
from polars.testing import assert_frame_equal

import rtheta
from rtheta import ReadOptions


class ReadOptionsTests(TestCase):
    def test_columns_names_arrays_and_projects_file_sources_in_the_same_load(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text("qty,sku,unused\n2,A,x\n", encoding="utf-8")
            frame = rtheta.read([path, [("B", 3)]], columns=["sku", "qty"])

        assert_frame_equal(frame, pl.DataFrame({"sku": ["A", "B"], "qty": [2, 3]}))

    def test_reads_raw_and_callable_arrays_with_explicit_orientation(self) -> None:
        rows = [("001", "2"), ("002", "3")]
        expected = pl.DataFrame({"qty": [2, 3], "sku": ["001", "002"]})
        kwargs = {
            "columns": ["qty", "sku"],
            "array_columns": ["sku", "qty"],
            "schema_overrides": {"qty": pl.Int64},
        }
        assert_frame_equal(rtheta.read(rows, **kwargs), expected)
        assert_frame_equal(
            rtheta.read(lambda: [("001", "002"), ("2", "3")], array_orient="col", **kwargs),
            expected,
        )
        assert_frame_equal(rtheta.read([rows[:1], rows[1:]], **kwargs), expected)

    def test_callable_disambiguates_arrays_with_sequence_cells(self) -> None:
        frame = rtheta.read(lambda: [([1, 2],), ([3],)], array_columns=["values"])
        assert_frame_equal(frame, pl.DataFrame({"values": [[1, 2], [3]]}))

    def test_combines_array_sources_with_a_file_and_initializes_once(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text("sku;qty\n001;2\n", encoding="utf-8")
            options = ReadOptions(
                array_columns=["sku", "qty"],
                schema_overrides={"sku": pl.String},
                initialize=lambda frame: frame.with_columns(total=pl.col("qty").sum()),
            )
            frame = options.load([path, [("002", 3)], lambda: [("003", 4)]], separator=";")

        assert_frame_equal(
            frame, pl.DataFrame({"sku": ["001", "002", "003"], "qty": [2, 3, 4], "total": [9, 9, 9]})
        )

    @skipUnless(find_spec("openpyxl"), "requires the optional openpyxl Excel reader")
    def test_loads_selected_excel_sheets_in_requested_order(self) -> None:
        with TemporaryDirectory() as directory:
            workbook = Path(directory) / "sales.xlsx"
            other = Path(directory) / "other.xlsx"
            rtheta.WriteOptions.write_workbook(
                workbook,
                [
                    (pl.DataFrame({"sku": [sku]}), rtheta.WriteOptions(sheetname=name))
                    for name, sku in (("First", 1), ("Skipped", 9), ("Second", 2))
                ],
            )
            rtheta.write(pl.DataFrame({"sku": [3]}), other, sheetname="Other")
            options = ReadOptions.from_schema_overrides({"sku": pl.String})
            selected = options.load(
                [(workbook, (name for name in ("Second", "First"))), (other, "Other")],
                engine="openpyxl",
            )
            single = options.load((workbook, "Second"), engine="openpyxl")
            pair_of_paths = options.load((str(workbook), str(other)), engine="openpyxl")

        assert_frame_equal(selected, pl.DataFrame({"sku": ["2", "1", "3"]}))
        assert_frame_equal(single, pl.DataFrame({"sku": ["2"]}))
        assert_frame_equal(pair_of_paths, pl.DataFrame({"sku": ["1", "3"]}))

    def test_rejects_empty_or_conflicting_excel_sheet_selection(self) -> None:
        with self.assertRaisesRegex(ValueError, "at least one non-empty sheet name"):
            rtheta.read([("report.xlsx", [])])
        with self.assertRaisesRegex(TypeError, "omit sheet_name and sheet_id"):
            rtheta.read([("report.xlsx", "First")], sheet_id=1)

    def test_package_read_accepts_read_options_and_native_reader_keywords(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "sales.csv"
            path.write_text("qty;sku\n2;001\n3;002\n", encoding="utf-8")
            frame = rtheta.read(
                path, columns=["sku"], schema_overrides={"sku": pl.String}, separator=";"
            )

        assert_frame_equal(frame, pl.DataFrame({"sku": ["001", "002"]}))

    def test_loads_mixed_files_in_order_and_initializes_after_concat(self) -> None:
        with TemporaryDirectory() as directory:
            csv = Path(directory) / "first.CSV"
            csv.write_text("qty,id,unused\n2,001,x\n", encoding="utf-8")
            tsv = Path(directory) / "second.tsv"
            tsv.write_text("id\tqty\tunused\n002\t3\ty\n", encoding="utf-8")

            options = ReadOptions(
                columns=["id", "qty"],
                schema_overrides={"id": pl.String},
                initialize=lambda frame: frame.with_columns(total=pl.col("qty").sum()),
            )
            frame = options.load(source for source in (str(csv), tsv))

        assert_frame_equal(
            frame, pl.DataFrame({"id": ["001", "002"], "qty": [2, 3], "total": [5, 5]})
        )

    def test_combines_a_database_reader_with_a_file_and_casts_both(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "ids.parquet"
            pl.DataFrame({"id": [10], "unused": ["x"]}).write_parquet(path)
            connection = connect(":memory:")
            try:
                query = partial(pl.read_database, "SELECT 20 AS id", connection)
                options = ReadOptions.from_schema_overrides({"id": pl.String})
                frame = options.load([path, query])
            finally:
                connection.close()

        assert_frame_equal(frame, pl.DataFrame({"id": ["10", "20"]}))

    def test_forwards_file_options_and_supports_relaxed_concatenation(self) -> None:
        with TemporaryDirectory() as directory:
            first = Path(directory) / "first.csv"
            first.write_text("qty;label\n2;first\n", encoding="utf-8")
            second = Path(directory) / "second.csv"
            second.write_text("qty;label\n3.5;second\n", encoding="utf-8")
            frame = ReadOptions(concat_how="vertical_relaxed").load(
                [first, second], separator=";"
            )

        assert_frame_equal(
            frame, pl.DataFrame({"qty": [2.0, 3.5], "label": ["first", "second"]})
        )

    def test_reuses_snapshotted_options_across_loads(self) -> None:
        with TemporaryDirectory() as directory:
            path = Path(directory) / "ids.csv"
            path.write_text("id,name\n001,one\n", encoding="utf-8")
            columns = ["id"]
            schema = pl.Schema({"id": pl.String})
            options = ReadOptions.from_schema_overrides(
                schema, columns, initialize=lambda frame: frame.rename({"id": "code"})
            )
            columns.append("name")
            schema["id"] = pl.Int64
            expected = pl.DataFrame({"code": ["001"]})

            assert_frame_equal(options.load(path), expected)
            assert_frame_equal(options.load(path), expected)

    def test_rejects_empty_sources_unknown_suffixes_and_non_frame_results(self) -> None:
        options = ReadOptions()
        with self.assertRaisesRegex(ValueError, "at least one source"):
            options.load(iter(()))
        with self.assertRaisesRegex(ValueError, r"unknown\.txt"):
            options.load("unknown.txt")
        with self.assertRaisesRegex(TypeError, "one Polars DataFrame, got dict"):
            options.load(lambda: {"sheet1": pl.DataFrame()})
