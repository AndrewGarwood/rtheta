"""
*`@file`* `types`
"""
from collections.abc import Callable
from enum import StrEnum
from os import PathLike
from typing import Literal, TypeAlias
import polars as pl
# from pyqi import BaseStrEnum, CallableRegistry

ColumnName: TypeAlias = str | StrEnum
ReadSource: TypeAlias = str | PathLike[str] | Callable[[], object]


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