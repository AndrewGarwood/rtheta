"""
*`@file`* `expr_compiler/types`
"""
from typing import (Any, Protocol)
import polars as pl


class ExprOperation(Protocol):
    """
    *`@protocol`* for `Callable` `(Expr, Any, /, *args, **kwargs) -> Expr`
    """
    def __call__(self, expr: pl.Expr, value: Any, /, *args, **kwargs) -> pl.Expr: ...

__all__ = ["ExprOperation"]