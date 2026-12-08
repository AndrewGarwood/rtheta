"""
*`@file`* `expr_compiler/registry`
""" # got so many opps, I need a registry for them
from .types import ExprOperation
from pyqi.models import (Operator, CallableRegistry)



_OPERATOR_FN_MAP: dict[Operator | str, ExprOperation] = {
    Operator.IS_EQUAL_TO: lambda col, v: col.eq(v),
    Operator.IS_NOT_EQUAL_TO: lambda col, v: col.ne_missing(v),
    Operator.IS_IN: lambda col, v: col.is_in(v), 
    Operator.IS_NOT_IN: lambda col, v: col.is_null() | col.is_in(v).not_(),
    Operator.CONTAINS:
        lambda col, v: (
            col.str.contains_any(v)
            if (isinstance(v, list)) 
            else col.str.contains(v)
        ),
    Operator.DOES_NOT_CONTAIN:
        lambda col, v: (
            col.is_null()
            |
            (
                col.str.contains_any(v)
                if (isinstance(v, list)) 
                else col.str.contains(v)
            ).not_() 
        ),
    Operator.IS_LESS_THAN: lambda col, v: col.lt(v),
    Operator.IS_GREATER_THAN: lambda col, v: col.gt(v),
    Operator.IS_LESS_THAN_OR_EQUAL_TO: lambda col, v: col.lt(v) | col.eq(v),
    Operator.IS_GREATER_THAN_OR_EQUAL_TO: lambda col, v: col.gt(v) | col.eq(v),
}
"""
DeprecationWarning: `is_in` with a collection of the same datatype is ambiguous and deprecated.
Please use `implode` to return to previous behavior.
See https://github.com/pola-rs/polars/issues/22149 for more information.
"""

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