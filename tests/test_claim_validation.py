import random

import pytest

from server.domain.claims.service import convert_energy, parse_numeric_quote, validate_span


def test_supporting_quote_must_be_verbatim() -> None:
    assert validate_span("MgH2 has a desorption enthalpy of 74.5 kJ mol−1 H2.", "74.5 kJ mol−1 H2")
    assert not validate_span("MgH2 result", "invented supporting quote")


def test_numeric_quote_is_deterministically_parsed() -> None:
    parsed = parse_numeric_quote("the value was 74.5 ± 1.2 kJ mol−1 H2")
    assert parsed is not None
    assert (parsed.value, parsed.unit, parsed.uncertainty) == (74.5, "kJ/mol_H2", 1.2)


def test_energy_unit_round_trip() -> None:
    electron_volts = convert_energy(96.485332, "kJ/mol_H2", "eV")
    assert electron_volts == pytest.approx(1.0, rel=1e-5)
    assert convert_energy(electron_volts, "eV", "kJ/mol_H2") == pytest.approx(96.485332, rel=1e-5)


def test_span_validation_property_for_generated_contexts() -> None:
    randomizer = random.Random(7)
    for _ in range(100):
        quote = "".join(randomizer.choice("abcdef ") for _ in range(16))
        chunk = f"prefix {quote} suffix"
        assert validate_span(chunk, quote)
        assert not validate_span(chunk, quote + "!")
