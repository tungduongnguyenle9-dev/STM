"""Shared constrained type aliases for short-term memory domain data."""

from datetime import UTC, datetime
from typing import Annotated, Literal, TypeAlias

from pydantic import AfterValidator, AwareDatetime, Field, StringConstraints

from .limits import (
    MAX_IDENTIFIER_LENGTH,
    MAX_LONG_TEXT_LENGTH,
    MAX_MEMORY_VALUE_ITEMS,
)

Priority: TypeAlias = Literal["critical", "high", "medium", "low"]

Identifier: TypeAlias = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=MAX_IDENTIFIER_LENGTH,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9._:-]*$",
    ),
]


def _normalize_utc(value: datetime) -> datetime:
    return value.astimezone(UTC)


UtcDatetime: TypeAlias = Annotated[AwareDatetime, AfterValidator(_normalize_utc)]

MemoryText: TypeAlias = Annotated[
    str,
    StringConstraints(max_length=MAX_LONG_TEXT_LENGTH),
]
StepText: TypeAlias = Annotated[
    str,
    StringConstraints(min_length=1, max_length=200),
]
MemoryInteger: TypeAlias = Annotated[
    int,
    Field(strict=True, ge=-(10**15), le=10**15),
]
MemoryFloat: TypeAlias = Annotated[
    float,
    Field(strict=True, allow_inf_nan=False, ge=-(10**15), le=10**15),
]
MemoryScalar: TypeAlias = MemoryText | MemoryInteger | MemoryFloat | bool
MemoryList: TypeAlias = Annotated[
    list[MemoryScalar],
    Field(max_length=MAX_MEMORY_VALUE_ITEMS),
]
MemoryDict: TypeAlias = Annotated[
    dict[Identifier, MemoryScalar],
    Field(max_length=MAX_MEMORY_VALUE_ITEMS),
]
MemoryValue: TypeAlias = MemoryScalar | MemoryList | MemoryDict
