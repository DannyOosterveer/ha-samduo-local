"""Shared entity base and error helpers."""

from __future__ import annotations

from typing import NoReturn

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import SamduoCoordinator


class SamduoEntity(CoordinatorEntity[SamduoCoordinator]):
    _attr_has_entity_name = True
    # Set by every platform; needed to suggest the entity id.
    platform_domain: str

    def __init__(self, coordinator: SamduoCoordinator, key: str) -> None:
        super().__init__(coordinator)
        self._key = key
        self._attr_translation_key = key
        self._attr_unique_id = f"{coordinator.entry.entry_id}_{key}"
        # Suggest the English object id whatever the UI language, so the
        # shipped dashboard and the docs match a Dutch or German install
        # too. Only a suggestion: existing entities keep their ids.
        if object_id := coordinator.object_id(self.platform_domain, key):
            self.entity_id = f"{self.platform_domain}.{object_id}"

    @property
    def device_info(self) -> DeviceInfo:
        return self.coordinator.device_info

    @property
    def data(self) -> dict:
        return self.coordinator.data or {}


def raise_set_failed(entity_name: str) -> NoReturn:
    raise HomeAssistantError(
        translation_domain=DOMAIN, translation_key="set_failed", translation_placeholders={"entity": entity_name}
    )


def raise_set_rejected(entity_name: str, reason: str) -> NoReturn:
    raise HomeAssistantError(
        translation_domain=DOMAIN,
        translation_key="set_rejected",
        translation_placeholders={"entity": entity_name, "reason": reason},
    )
