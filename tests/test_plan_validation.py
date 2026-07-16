import pytest

from server.domain.plans.service import default_parameters, validate_parameters


def test_template_parameters_validate() -> None:
    assert validate_parameters(default_parameters("ml_potential"))[0]["name"] == "dopants"


def test_force_tolerance_stays_in_template_range() -> None:
    parameters = default_parameters("ml_potential")
    next(item for item in parameters if item["name"] == "fmax")["value"] = 0.5
    with pytest.raises(ValueError, match="PLAN_PARAMETER_OUT_OF_RANGE"):
        validate_parameters(parameters)


def test_plan_requires_each_template_parameter_once() -> None:
    parameters = default_parameters("ml_potential")
    parameters[-1]["name"] = "dopants"
    with pytest.raises(ValueError, match="PLAN_PARAMETER_OUT_OF_RANGE"):
        validate_parameters(parameters)
