# Compiling filters into Polars expressions

`ExprOperationCompiler.compile(node, /, *, schema=None)` turns a
`pyqi.models.Filter` or `FilterGroup` into a `polars.Expr`. It does not read
data or filter a frame itself. Pass the resulting expression to
`DataFrame.filter()` or `LazyFrame.filter()`.

## Filters and groups

A `Filter` specifies a column (`field`), an `Operator`, and a comparison
`value`. Set `negate=True` to invert the resulting expression. A `FilterGroup`
combines filters or nested groups with `LogicalOperator.AND` (the default) or
`LogicalOperator.OR`. Every group must contain at least one child.

```python
import polars as pl
from pyqi.models import Filter, FilterGroup, LogicalOperator, Operator

from rtheta import ExprOperationCompiler

orders = pl.DataFrame({
    "sku": ["A-100", "B-200", "C-300"],
    "status": ["open", "held", "open"],
    "quantity": [12, 14, 3],
})

rule = FilterGroup(filters=[
    Filter("quantity", Operator.IS_GREATER_THAN_OR_EQUAL_TO, "10"),
    FilterGroup(
        operator=LogicalOperator.OR,
        filters=[
            Filter("status", Operator.IS_EQUAL_TO, "open"),
            Filter("sku", Operator.IS_IN, ["B-200"]),
        ],
    ),
])

predicate = ExprOperationCompiler.compile(rule, schema=orders.schema)
result = orders.filter(predicate)  # Keeps A-100 and B-200.
```

Passing a schema checks that each field exists and lets the compiler convert
values to the corresponding column types. Here `"10"` is cast to the integer
type of `quantity`. Membership values must be a non-string sequence, such as a
list or tuple, and its elements must be compatible with the column type. If
conversion fails, compilation raises an error. For a `LazyFrame`, pass
`collect_schema()` if you need this validation. Without a schema, values are
passed to the operator as supplied, and Polars handles type compatibility.

For filters loaded from configuration, use `Filter.from_dict()` or
`FilterGroup.from_dict()` before compiling; `compile()` expects model objects,
not raw dictionaries.

## Built-in operators

| Purpose | `Operator` members |
| --- | --- |
| Equality | `IS_EQUAL_TO`, `IS_NOT_EQUAL_TO` |
| Ordering | `IS_LESS_THAN`, `IS_LESS_THAN_OR_EQUAL_TO`, `IS_GREATER_THAN`, `IS_GREATER_THAN_OR_EQUAL_TO` |
| Membership | `IS_IN`, `IS_NOT_IN` |
| String matching | `CONTAINS`, `DOES_NOT_CONTAIN` |

String matching uses a regular expression for a single string. A list of
strings matches any of the literals; compile that form without a schema so
the list is passed to the operator unchanged. `IS_NOT_IN` and
`DOES_NOT_CONTAIN` also match null rows. This differs from simply negating the
corresponding positive filter, which can still produce null.

## Extending the registry

Not every `pyqi.models.Operator` has a built-in implementation. Use
`ExprOperationRegistry.keys()` to see what the current process supports.
Register a callable taking the column expression and the filter value to add
support for another `Operator` member:

```python
from rtheta import ExprOperationRegistry

@ExprOperationRegistry.register(Operator.STARTS_WITH)
def starts_with(column: pl.Expr, value: str, /) -> pl.Expr:
    return column.str.starts_with(value)

starts_with_a = Filter("sku", Operator.STARTS_WITH, "A-")
result = orders.filter(ExprOperationCompiler.compile(starts_with_a))
```

Registration changes the shared registry for the current process. Register an
operator once during setup; replacing an existing implementation requires
`replace=True`.
