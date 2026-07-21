"""Hydrogen-storage pack vocabulary shared by extraction and graph services."""

import re
from pathlib import Path
from typing import Any

import yaml

PROPERTIES: dict[str, dict[str, Any]] = yaml.safe_load(
    (Path("packs/hydrogen-storage/ontology/properties.yaml")).read_text()
)["properties"]
UNMAPPABLE = "UNMAPPABLE"
CONDITION_KEYS = ("catalyst", "additive", "dopant", "loading", "treatment")
CONDITION_IDENTITY_KEYS = ("catalyst", "additive", "dopant", "loading")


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


def normalize_unit_token(value: object) -> str:
    """Compare unit spellings without treating typography as scientific meaning."""
    normalized = str(value).strip().casefold().translate(str.maketrans({"₂": "2", "−": "-", "–": "-", "·": " ", "⋅": " "}))  # type: ignore[arg-type]
    return re.sub(r"[\s._/\-]+", "", normalized)


def canonical_unit(value: object, property_id: str | None = None) -> str:
    """Resolve a pack-declared unit alias to its canonical display/storage form."""
    if value is None:
        return ""
    token = normalize_unit_token(value)
    details = [PROPERTIES[property_id]] if property_id in PROPERTIES else PROPERTIES.values()
    for item in details:
        expected = str(item["unit"])
        if token in {normalize_unit_token(alias) for alias in [expected, *item.get("unit_aliases", [])]}:
            return expected
    if property_id in PROPERTIES:
        return canonical_unit(value)
    return str(value)


def unit_is_compatible(property_id: str | None, unit: object) -> bool:
    if property_id in {None, UNMAPPABLE} or unit is None:
        return True
    if property_id not in PROPERTIES:
        return False
    expected = str(PROPERTIES[property_id]["unit"])
    actual = canonical_unit(unit)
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


def normalized_conditions(value: object) -> dict[str, str | None] | None:
    """Return the structured qualifier shape, or None for legacy/free-text data."""
    if value is None:
        return {key: None for key in CONDITION_KEYS}
    if not isinstance(value, dict):
        return None
    normalized: dict[str, str | None] = {}
    for key in CONDITION_KEYS:
        item = value.get(key)
        normalized[key] = " ".join(str(item).lower().split()) if item is not None else None
    return normalized


def conditions_are_compatible(left: object, right: object, left_property: str | None = None, right_property: str | None = None) -> bool:
    """Compare qualified systems, honoring pack-declared property sensitivities."""
    left_conditions = normalized_conditions(left)
    right_conditions = normalized_conditions(right)
    if left_conditions is None or right_conditions is None:
        return False
    left_insensitive = set(PROPERTIES.get(left_property or "", {}).get("condition_insensitive_to", []))
    right_insensitive = set(PROPERTIES.get(right_property or "", {}).get("condition_insensitive_to", []))
    keys = [key for key in CONDITION_IDENTITY_KEYS if key not in left_insensitive.intersection(right_insensitive)]
    return all(left_conditions[key] == right_conditions[key] for key in keys)


def comparable_property_ids(property_id: str) -> set[str]:
    if property_id not in PROPERTIES:
        return {property_id}
    return {property_id, *PROPERTIES[property_id].get("comparable_with", {})}


def comparison_transform(left_property: str, right_property: str) -> str:
    """Return the pack-declared transform for the right value into the left convention."""
    if left_property == right_property:
        return "identity"
    return str(PROPERTIES.get(left_property, {}).get("comparable_with", {}).get(right_property, "incompatible"))


def conflict_noise_floor(property_id: str, unit: str) -> float:
    """Return the pack's absolute comparison floor in the normalized unit."""
    floor = PROPERTIES.get(property_id, {}).get("noise_floor")
    if not floor or canonical_unit(floor.get("unit")) != canonical_unit(unit):
        return 0.0
    return float(floor["value"])
