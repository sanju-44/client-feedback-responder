"""Data shapes passed between modules. Modules agree on these, never on each other's code.

Pydantic v2 models with `frozen=True`. Adding an optional field is allowed. Renaming or removing
a field another module reads is not. Each contract is added with the first module that needs it.
"""
