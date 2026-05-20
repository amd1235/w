"""Immutable, strictly-validated Pydantic base models.

These base classes enforce the architectural rule that all domain objects
must be immutable and fully typed.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ImmutableModel(BaseModel):
    """Frozen Pydantic model with strict validation.

    All domain objects in the cognitive pipeline should subclass this.
    """

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
        validate_assignment=True,
        str_strip_whitespace=True,
        populate_by_name=True,
        use_enum_values=False,
    )
