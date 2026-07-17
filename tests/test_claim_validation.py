import random

import pytest

from server.domain.claims.service import convert_energy, matching_claimed_numeric, normalized_span_offsets, parse_numeric_quote, same_measurement_identity, validate_span


def test_supporting_quote_must_be_verbatim() -> None:
    assert validate_span("MgH2 has a desorption enthalpy of 74.5 kJ mol−1 H2.", "74.5 kJ mol−1 H2")
    assert not validate_span("MgH2 result", "invented supporting quote")


def test_supporting_quote_allows_whitespace_normalization_and_keeps_original_offsets() -> None:
    chunk = "Prefix: the desorption\n  enthalpy was 74.5 kJ mol−1 H2. Suffix"
    quote = "the desorption enthalpy was 74.5 kJ mol−1 H2."

    assert normalized_span_offsets(chunk, quote) == (chunk.index("the"), chunk.index(". Suffix") + 1)
    assert validate_span(chunk, quote)
    assert not validate_span(chunk, "the desorption enthalpy was 75.0 kJ mol−1 H2.")


def test_supporting_quote_allows_table_fragment_whitespace() -> None:
    chunk = "TABLE 4\n\nCompound\tFormation enthalpy\nMg14TiH32 (Ti4+)\t−29.79"
    quote = "TABLE 4 Compound Formation enthalpy Mg14TiH32 (Ti4+) −29.79"

    assert validate_span(chunk, quote)
    assert not validate_span(chunk, "TABLE 4 Compound Formation enthalpy Mg14TiH32 (Ti4+) −30.00")


def test_same_source_measurement_identity_deduplicates_overlapping_windows() -> None:
    first = {"property": "desorbed_hydrogen_capacity", "value": 3.72, "unit": "wt%", "conditions": {"catalyst": "WS2", "additive": None, "dopant": None, "loading": None, "treatment": "first wording"}}
    duplicate = {**first, "conditions": {**first["conditions"], "treatment": "FIRST   WORDING"}}
    changed = {**first, "value": 3.73}

    assert same_measurement_identity(first, duplicate)
    assert not same_measurement_identity(first, changed)


def test_numeric_quote_is_deterministically_parsed() -> None:
    parsed = parse_numeric_quote("the value was 74.5 ± 1.2 kJ mol−1 H2")
    assert parsed is not None
    assert (parsed.value, parsed.unit, parsed.uncertainty) == (74.5, "kJ/mol_H2", 1.2)


def test_numeric_reparse_preserves_attributed_value_when_a_quote_has_multiple_measurements() -> None:
    quote = "MoS2 yielded 4.6 wt%, whereas WS2 yielded 3.72 wt%."

    matched = matching_claimed_numeric(quote, 3.72, "wt%")

    assert matched is not None
    assert (matched.value, matched.unit) == (3.72, "wt%")
    assert matching_claimed_numeric(quote, 5.0, "wt%") is None


def test_energy_unit_round_trip() -> None:
    electron_volts = convert_energy(96.485332, "kJ/mol_H2", "eV")
    assert electron_volts == pytest.approx(1.0, rel=1e-5)
    assert convert_energy(electron_volts, "eV", "kJ/mol_H2") == pytest.approx(96.485332, rel=1e-5)
    assert convert_energy(96.485332, "kJ/mol.H2", "e-v") == pytest.approx(1.0, rel=1e-5)


def test_span_validation_property_for_generated_contexts() -> None:
    randomizer = random.Random(7)
    for _ in range(100):
        quote = "".join(randomizer.choice("abcdef ") for _ in range(16))
        chunk = f"prefix {quote} suffix"
        assert validate_span(chunk, quote)
        assert not validate_span(chunk, quote + "!")
