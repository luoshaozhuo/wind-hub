"""Verified device and farm state input port."""

from __future__ import annotations

from typing import Protocol, TypeVar

from energy_manager.domain.value_objects.device import Sample

BindingT_contra = TypeVar("BindingT_contra", contravariant=True)


class DeviceStateInputPort(Protocol[BindingT_contra]):
    """Read only explicitly configured point identities."""

    @property
    def nil_count(self) -> int | None: ...

    async def ping(self) -> None: ...

    async def read(
        self, bindings: tuple[BindingT_contra, ...]
    ) -> dict[tuple[str, str], Sample]: ...
