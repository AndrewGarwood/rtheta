import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from xml.etree import ElementTree
from zipfile import ZipFile

import polars as pl
from polars.testing import assert_frame_equal

import rtheta
from rtheta import WriteOptions


_MAIN_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class WriteOptionsTests(TestCase):
    def test_package_write_sets_excel_names_and_forwards_writer_keywords(self) -> None:
        frame = pl.DataFrame({"value": [1]})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.xlsx"
            result = rtheta.write(
                frame, path, sheetname="Summary", tablename="ExcessData", position="B2"
            )
            self.assertEqual(result, path)
            with ZipFile(path) as workbook:
                root = ElementTree.fromstring(workbook.read("xl/workbook.xml"))
                sheets = root.findall(f"{_MAIN_NS}sheets/{_MAIN_NS}sheet")
                self.assertEqual([sheet.get("name") for sheet in sheets], ["Summary"])
                table = ElementTree.fromstring(workbook.read("xl/tables/table1.xml"))
                self.assertEqual((table.get("displayName"), table.get("ref")), ("ExcessData", "B2:B3"))

    def test_persists_table_names_without_clashing_with_generated_names(self) -> None:
        detail = pl.DataFrame({"sku": ["001", "002"], "quantity": [12, 5]})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.xlsx"
            WriteOptions.write_workbook(
                path,
                [
                    (detail, WriteOptions()),
                    (detail, WriteOptions(sheetname="Sheet1", tablename="Frame0")),
                ],
            )
            with ZipFile(path) as workbook:
                sheet = ElementTree.fromstring(workbook.read("xl/worksheets/sheet2.xml"))
                self.assertIsNotNone(sheet.find(f"{_MAIN_NS}tableParts/{_MAIN_NS}tablePart"))
                table = ElementTree.fromstring(workbook.read("xl/tables/table2.xml"))
                self.assertEqual(
                    (table.get("name"), table.get("displayName"), table.get("ref")),
                    ("Frame0", "Frame0", "A1:B3"),
                )
                generated = ElementTree.fromstring(workbook.read("xl/tables/table1.xml"))
                self.assertEqual(generated.get("name"), "Frame1")

    def test_rejects_names_excel_would_not_accept(self) -> None:
        frame = pl.DataFrame({"value": [1]})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.xlsx"
            with self.assertRaisesRegex(ValueError, "cannot be a cell reference"):
                WriteOptions(tablename="FOO1").write(frame, path)
            with self.assertRaisesRegex(ValueError, "cannot contain spaces"):
                WriteOptions(tablename="Invalid Name").write(frame, path)
            self.assertFalse(path.exists())

    def test_failed_xlsx_overwrite_preserves_existing_output(self) -> None:
        frame = pl.DataFrame({"value": [1]})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.xlsx"
            options = WriteOptions(tablename="SummaryData")
            options.write(frame, path)
            original = path.read_bytes()
            with self.assertRaises(FileExistsError):
                options.write(frame, path)
            with self.assertRaisesRegex(ValueError, "Duplicate Excel"):
                WriteOptions.write_workbook(
                    path,
                    [(frame, options), (frame, WriteOptions(tablename="summarydata"))],
                    overwrite=True,
                )
            self.assertEqual(path.read_bytes(), original)

    def test_writes_tsv_and_forwards_native_writer_options(self) -> None:
        frame = pl.DataFrame({"sku": ["a"], "quantity": [12]})
        with TemporaryDirectory() as directory:
            path = Path(directory) / "report.TSV"
            WriteOptions().write(frame, path)
            self.assertIn("sku\tquantity", path.read_text(encoding="utf-8"))
            WriteOptions().write(frame, path, overwrite=True, separator=";")
            assert_frame_equal(pl.read_csv(path, separator=";"), frame)

    @skipUnless(os.environ.get("RTHETA_TEST_EXCEL_COM") == "1", "requires desktop Excel")
    def test_excel_com_finds_saved_table_and_can_use_it_as_a_pivot_source(self) -> None:
        from win32com.client import DispatchEx

        with TemporaryDirectory() as directory:
            frame = pl.DataFrame({"sku": ["001", "002"], "quantity": [12, 5]})
            path = Path(directory) / "report.xlsx"
            rtheta.write(frame, path, sheetname="Summary", tablename="ExcessData")

            excel = DispatchEx("Excel.Application")
            try:
                excel.DisplayAlerts = False
                workbook = excel.Workbooks.Open(str(path), UpdateLinks=0, ReadOnly=True)
                try:
                    table = workbook.Worksheets("Summary").ListObjects.Item("ExcessData")
                    self.assertEqual(table.Name, "ExcessData")
                    self.assertEqual(table.DisplayName, "ExcessData")
                    self.assertEqual(table.Range.Address, "$A$1:$B$3")
                    cache = workbook.PivotCaches().Create(SourceType=1, SourceData=table.Name)
                    pivot = cache.CreatePivotTable(
                        TableDestination=workbook.Worksheets.Add().Range("A1"),
                        TableName="ExcessPivot",
                    )
                    self.assertEqual(pivot.Name, "ExcessPivot")
                finally:
                    workbook.Close(False)
            finally:
                excel.Quit()
