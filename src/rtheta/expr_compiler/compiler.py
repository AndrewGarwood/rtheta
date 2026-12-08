"""
*`@module`* `expr_compiler/compiler`
- `fka` `class PolarsFilterCompiler`

```
def compile(
    node: Filter | FilterGroup, 
    /,
    *,
    schema: pl.Schema | None=None
) -> pl.Expr
```
"""
from typing import (Any, Sequence, Callable)
from functools import reduce
import polars as pl
from pyqi.models import (Operator, Filter, FilterGroup, LogicalOperator)
from pyqi.utils.module import export
from lute import LogMsg, annotate
import operator as opmodule

from .op_registry import EXPR_OPERATION_REGISTRY

COLLECTION_OPERATORS = frozenset({Operator.IS_IN, Operator.IS_NOT_IN})


def compile(
    node: Filter | FilterGroup, 
    /,
    *,
    schema: pl.Schema | None=None
) -> pl.Expr:
    if (isinstance(node, Filter)):
        return compile_filter(node, schema=schema)
    if (isinstance(node, FilterGroup)):
        return compile_group(node, schema=schema)
    raise TypeError(f"Unsupported filter node: {type(node).__name__}")


def compile_filter(
    _filter: Filter, 
    /,
    *,
    schema: pl.Schema | None=None
) -> pl.Expr:
    try:
        func = EXPR_OPERATION_REGISTRY[_filter.operator]
        col = pl.col(_filter.field)
        val = _filter.value
        if (schema is not None):
            val = coerce_value_dtype(_filter, schema=schema)
        expr =  func(col, val)
        return (expr.not_() if _filter.negate else expr)
    except KeyError as e:
        raise ValueError(LogMsg.err(
            e,
            f"Error creating Expr from Filter (unsupported operator ?)",
            filter=_filter.__str__(),
            available_operators=list(EXPR_OPERATION_REGISTRY.keys())
        )) from e


def compile_group(
    group: FilterGroup, 
    /,
    *,
    schema: pl.Schema | None=None
) -> pl.Expr:
    exprs = [
        compile(item, schema=schema) 
        for item in group.filters
    ]
    return combine(exprs, group.operator)


def combine(
    exprs: Sequence[pl.Expr], 
    operator: LogicalOperator
) -> pl.Expr:
    if (not exprs):
        raise ValueError(f"Sequence of pl.Expr must not be empty")
    combine_func: Callable[[Any, Any], Any] | None = None
    match operator:
        case LogicalOperator.AND:
            combine_func = opmodule.and_
        case LogicalOperator.OR:
            combine_func = opmodule.or_
        case _: 
            raise ValueError(LogMsg.bad_arg(
                operator, 
                "FilterGroup.operator", 
                "Unsupported logical operator", 
                LogicalOperator
            ))
    return reduce(combine_func, exprs)

def coerce_value_dtype(_filter: Filter, /, schema: pl.Schema) -> Any:
    dtype: pl.DataType | None = None
    try:
        dtype = schema[_filter.field]
    except KeyError as e:
        raise ValueError(LogMsg.err(
            e, 
            f"Filter.field not found in schema",
            field=_filter.field,
            avaialble_columns=list(schema.keys())
        ))
    if _filter.operator in COLLECTION_OPERATORS:
        return coerce_collection(_filter.value, field=_filter.field, dtype=dtype)
    return coerce_scalar(_filter.value, dtype, field=_filter.field)


def coerce_scalar(
    value: Any, 
    dtype: pl.DataType, 
    field: str
):
    if value is None:
        return None
    try:
        return (
            pl.Series(
                name=field, 
                values=[value]
            )
            .cast(dtype, strict=True)
            .item()
        )
    except Exception as e:
        raise ValueError(LogMsg.err(
            e, 
            f"Failed to convert Filter.value to compatible scalar type",
            field=field,
            value=annotate(value),
            dtype=str(dtype)
        )) from e


def coerce_collection(
    value: Any,
    dtype: pl.DataType,
    field: str,
) -> pl.Series:
    if (isinstance(value, (str, bytes)) 
        or not isinstance(value, Sequence)
    ):
        raise TypeError(LogMsg.bad_arg(
            value, 
            "Filter.value", 
            "Collection Operator requires Sequence of values", 
            list, tuple, Sequence
        ))
    try:
        return pl.Series(
            name=field,
            values=value,
            dtype=dtype,
            strict=True,
        )
    except Exception as e:
        raise ValueError(LogMsg.err(
            e, 
            f"Failed to convert Filter.value to compatible scalar type",
            field=field,
            value=annotate(value),
            dtype=str(dtype)
        )) from e


__all__ = export(
    compile, 
    compile_filter, 
    compile_group, 
    combine, 
    coerce_value_dtype, 
    coerce_scalar, 
    coerce_collection, 
    "COLLECTION_OPERATORS"
)