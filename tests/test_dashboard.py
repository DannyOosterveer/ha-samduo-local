"""Every entity id the shipped dashboard references must exist."""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

DASHBOARD = Path(__file__).parent.parent / "dashboard" / "samduo_dashboard.yaml"
DASHBOARD_NL = DASHBOARD.with_name("samduo_dashboard_nl.yaml")
MAKE_DASHBOARD = Path(__file__).parent.parent / "scripts" / "make_dashboard.py"
ENTITY_ID = re.compile(r"entity: ((?:sensor|binary_sensor|select|number|switch|text|button)\.samduo_[a-z0-9_]+)")


async def test_dashboard_entities_exist(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    referenced = set(ENTITY_ID.findall(DASHBOARD.read_text()))
    assert len(referenced) > 40
    missing = sorted(entity_id for entity_id in referenced if hass.states.get(entity_id) is None)
    assert missing == []


async def test_dutch_dashboard_matches_the_generator(hass: HomeAssistant, setup_integration: MockConfigEntry) -> None:
    """The Dutch file is generated from the English one; every id in it is a
    Dutch rendering of an entity that exists."""
    spec = importlib.util.spec_from_file_location("make_dashboard", MAKE_DASHBOARD)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert DASHBOARD_NL.read_text() == module.render("nl")

    mapping = module.entity_id_map("nl")
    english_ids = set(ENTITY_ID.findall(DASHBOARD.read_text()))
    dutch_ids = set(ENTITY_ID.findall(DASHBOARD_NL.read_text()))
    assert dutch_ids == {mapping[entity_id] for entity_id in english_ids}
    assert "sensor.samduo_laadpercentage" in dutch_ids
