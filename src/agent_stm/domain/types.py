"""Shared constrained type aliases for short-term memory domain data."""

from typing import Literal, TypeAlias

Priority: TypeAlias = Literal["critical", "high", "medium", "low"]

MemoryScalar: TypeAlias = str | int | float | bool
MemoryValue: TypeAlias = MemoryScalar | list[MemoryScalar] | dict[str, MemoryScalar]
