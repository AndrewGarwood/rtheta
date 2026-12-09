"""
*`@file`* `expr_compiler/registry`
"""
import polars as pl
from .types import ExprOperation
from pyqi.models import (Operator, CallableRegistry)


_OPERATOR_FN_MAP: dict[Operator | str, ExprOperation] = {
    Operator.IS_EQUAL_TO: 
        lambda expr, v: expr.eq(v),
    Operator.IS_NOT_EQUAL_TO: 
        lambda expr, v: expr.ne_missing(v),
    Operator.IS_IN: 
        lambda expr, v: expr.is_in(
            list(v) if not isinstance(v, pl.Series) 
            else v.implode() # handle deprecation warning https://github.com/pola-rs/polars/issues/22149
        ), 
    Operator.IS_NOT_IN: 
        lambda expr, v: (expr.is_null() | expr.is_in(v).not_()),
    Operator.CONTAINS:
        lambda expr, v: (
            expr.str.contains_any(v)
            if (isinstance(v, list)) 
            else expr.str.contains(v)
        ),
    Operator.DOES_NOT_CONTAIN:
        lambda expr, v: (
            expr.is_null()
            |
            (
                expr.str.contains_any(v)
                if (isinstance(v, list)) 
                else expr.str.contains(v)
            ).not_() 
        ),
    Operator.IS_LESS_THAN: 
        lambda expr, v: expr.lt(v),
    Operator.IS_GREATER_THAN: 
        lambda expr, v: expr.gt(v),
    Operator.IS_LESS_THAN_OR_EQUAL_TO: 
        lambda expr, v: expr.lt(v) | expr.eq(v),
    Operator.IS_GREATER_THAN_OR_EQUAL_TO: 
        lambda expr, v: expr.gt(v) | expr.eq(v),
}

EXPR_OPERATION_REGISTRY: CallableRegistry[
    Operator,
    ExprOperation
] = CallableRegistry(
    Operator, 
    name="PolarsExprOperationRegistry",
    fn_map=_OPERATOR_FN_MAP
)
"""
constructed with `_OPERATOR_FN_MAP` which currently handles:
```
Operator.IS_EQUAL_TO,
Operator.IS_NOT_EQUAL_TO,
Operator.IS_IN, 
Operator.IS_NOT_IN,
Operator.CONTAINS,
Operator.DOES_NOT_CONTAIN,
Operator.IS_LESS_THAN,
Operator.IS_GREATER_THAN,
Operator.IS_LESS_THAN_OR_EQUAL_TO,
Operator.IS_GREATER_THAN_OR_EQUAL_TO,
```
"""


__all__ = ["EXPR_OPERATION_REGISTRY"]