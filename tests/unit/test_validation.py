from __future__ import annotations

from typing import ClassVar

import pytest
from pydantic import ValidationError

from wyckoff_cog.core.validation import ImmutableModel


class _Sample(ImmutableModel):
    name: str
    value: int


class _SampleWithDefaults(ImmutableModel):
    name: str
    value: int = 0


class TestImmutableModel:
    def test_construction_validates(self) -> None:
        obj = _Sample(name="x", value=1)
        assert obj.name == "x"
        assert obj.value == 1

    def test_extra_fields_rejected(self) -> None:
        with pytest.raises(ValidationError):
            _Sample(name="x", value=1, extra="boom")  # type: ignore[call-arg]

    def test_strips_whitespace(self) -> None:
        obj = _Sample(name="  trimmed  ", value=1)
        assert obj.name == "trimmed"

    def test_is_frozen(self) -> None:
        obj = _Sample(name="x", value=1)
        with pytest.raises(ValidationError):
            obj.value = 2  # type: ignore[misc]

    def test_equality_by_fields(self) -> None:
        a = _Sample(name="x", value=1)
        b = _Sample(name="x", value=1)
        c = _Sample(name="y", value=1)
        assert a == b
        assert a != c

    def test_defaults_work(self) -> None:
        obj = _SampleWithDefaults(name="x")
        assert obj.value == 0


# Re-export to silence unused-import warnings in some setups.
_USED_CLASSVAR: ClassVar[int] = 0
