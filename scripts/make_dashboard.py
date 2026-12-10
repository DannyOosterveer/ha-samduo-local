"""Render the shipped dashboard with entity ids in another language.

Since 0.1.4 the integration suggests English entity ids whatever the Home
Assistant language, so a fresh install can paste ``samduo_dashboard.yaml``
as it is. An install made earlier in a Dutch (or German, ...) Home Assistant
has entity ids in that language; this script rewrites the dashboard for it.

    python scripts/make_dashboard.py nl > dashboard/samduo_dashboard_nl.yaml

The device is assumed to be named "Samduo", as in the English dashboard.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from slugify import slugify  # python-slugify, the library Home Assistant uses

ROOT = Path(__file__).resolve().parent.parent
COMPONENT = ROOT / "custom_components" / "samduo"
DASHBOARD = ROOT / "dashboard" / "samduo_dashboard.yaml"
DEVICE_NAME = "Samduo"


def object_id(name: str) -> str:
    return slugify(f"{DEVICE_NAME} {name}", separator="_")


def entity_id_map(language: str) -> dict[str, str]:
    """English entity id -> entity id in ``language``, for every entity."""
    english = json.loads((COMPONENT / "strings.json").read_text())["entity"]
    other = json.loads((COMPONENT / "translations" / f"{language}.json").read_text())["entity"]
    mapping: dict[str, str] = {}
    for platform, entities in english.items():
        for key, texts in entities.items():
            translated = other.get(platform, {}).get(key, {}).get("name", texts["name"])
            mapping[f"{platform}.{object_id(texts['name'])}"] = f"{platform}.{object_id(translated)}"
    return mapping


def render(language: str) -> str:
    mapping = entity_id_map(language)
    pattern = re.compile(r"\b(sensor|binary_sensor|select|number|switch|text|button)\.samduo_[a-z0-9_]+\b")

    def replace(match: re.Match[str]) -> str:
        return mapping.get(match.group(0), match.group(0))

    header = (
        f"# Generated from samduo_dashboard.yaml for a Home Assistant in '{language}'\n"
        "# (installs made before 0.1.4 have entity ids in the UI language).\n"
        "# Regenerate with: python scripts/make_dashboard.py "
        f"{language}\n"
    )
    return header + pattern.sub(replace, DASHBOARD.read_text())


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    sys.stdout.write(render(sys.argv[1]))
