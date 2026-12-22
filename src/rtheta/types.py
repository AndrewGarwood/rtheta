"""
*`@file`* `types`
"""
from collections.abc import Callable, Iterable, Sequence
from enum import StrEnum
from os import PathLike
from pathlib import PurePath
from typing import Literal, TypeAlias, TypeGuard
import polars as pl

from ._io_constants import EXCEL_SUFFIXES

ColumnName: TypeAlias = str | StrEnum
ExcelSheetSource: TypeAlias = tuple[
    str | PathLike[str], 
    str | Iterable[str]
]
"""
`(filepath, sheetname(s)) := (StrPath, Arbitrary[str])`
"""
Array2D: TypeAlias = Sequence[Sequence[object]]
ReadSource: TypeAlias = (
    str 
    | PathLike[str] 
    | ExcelSheetSource 
    | Array2D 
    | Callable[[], object | pl.DataFrame | Array2D]
)
"""
1. `filepath := StrPath`
2. `(filepath, sheetname(s)) := (StrPath, Arbitrary[str])`
3. `Array2D := Sequence[Sequence[object]]`
4. `callable := Callable[[], object]` - expected to return `pl.DataFrame` or `Array2D`

"""


def is_excel_sheet_source(value: object) -> TypeGuard[ExcelSheetSource]:
    return (
        isinstance(value, tuple)
        and len(value) == 2
        and isinstance(value[0], (str, PathLike))
        and PurePath(value[0]).suffix.lower() in EXCEL_SUFFIXES
        and isinstance(value[1], Iterable)
    )


def is_array2d(value: object) -> TypeGuard[Array2D]:
    return (
        isinstance(value, Sequence)
        and not isinstance(value, (str, bytes, bytearray))
        and all(
            isinstance(row, Sequence) and not isinstance(row, (str, bytes, bytearray))
            for row in value
        )
    )


def is_read_source(value: object) -> TypeGuard[ReadSource]:
    return (
        isinstance(value, (str, PathLike))
        or callable(value)
        or is_excel_sheet_source(value)
        or is_array2d(value)
    )


# can't import metaclasses directly from `\.venv\Lib\site-packages\polars\datatypes\classes.py`
Temporal: TypeAlias = (
    type[pl.Date] | type[pl.Datetime] | type[pl.Time]
)

SignedInteger: TypeAlias = (
    type[pl.Int8] 
    | type[pl.Int16] 
    | type[pl.Int32] 
    | type[pl.Int64] 
    | type[pl.Int128] 
)

UnsignedInteger: TypeAlias = (
    type[pl.UInt8] 
    | type[pl.UInt16] 
    | type[pl.UInt32] 
    | type[pl.UInt64]
)

Integer: TypeAlias = (SignedInteger | UnsignedInteger)
Float: TypeAlias = (
    type[pl.Float16] |
    type[pl.Float32] |
    type[pl.Float64] 
)

Numeric: TypeAlias = Integer | Float
String: TypeAlias = type[pl.String]
Boolean: TypeAlias = type[pl.Boolean]
PolarsDataType: TypeAlias = (
    String | Boolean | Numeric | Temporal
)

ConcatMethod: TypeAlias = Literal[
    'vertical', 'vertical_relaxed', 
    'diagonal', 'diagonal_relaxed', 
    'horizontal', 
    'align', 'align_full', 'align_inner', 'align_left', 'align_right'
]