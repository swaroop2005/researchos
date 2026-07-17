"""Hydrogen-storage pack vocabulary shared by extraction and graph services."""

import re
from pathlib import Path
from typing import Any

import yaml

PROPERTIES: dict[str, dict[str, Any]] = yaml.safe_load(
    (Path("packs/hydrogen-storage/ontology/properties.yaml")).read_text()
)["properties"]
UNMAPPABLE = "UNMAPPABLE"


def normalize_property_name(value: str) -> str:
    return re.sub(r"_+", "_", re.sub(r"[^a-z0-9]+", "_", value.lower())).strip("_")


PROPERTY_ALIASES = {
    normalize_property_name(alias): property_id
    for property_id, details in PROPERTIES.items()
    for alias in [property_id, *details.get("aliases", [])]
}


def canonical_property(value: object) -> str | None:
    if not isinstance(value, str) or not value.strip():
        return None
    if value == UNMAPPABLE:
        return UNMAPPABLE
    return PROPERTY_ALIASES.get(normalize_property_name(value))


def unit_is_compatible(property_id: str | None, unit: object) -> bool:
    if property_id in {None, UNMAPPABLE} or unit is None:
        return True
    expected = PROPERTIES[property_id]["unit"]
    actual = str(unit)
    if actual == expected:
        return True
    # Energies are explicitly comparable per H2 elsewhere in the service layer.
    return {actual, expected} == {"kJ/mol_H2", "eV"}


def extraction_property_context() -> str:
    lines = ["CANONICAL HYDROGEN-STORAGE PROPERTIES (use the ID exactly; do not invent variants):"]
    for property_id, details in PROPERTIES.items():
        aliases = "; ".join(details.get("aliases", []))
        lines.append(f"- {property_id} [{details['unit']}]: {details['description']} (maps: {aliases})")
    lines.append(f"If no item applies, set property to {UNMAPPABLE}.")
    return "\n".join(lines)
