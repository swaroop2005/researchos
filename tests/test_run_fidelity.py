from server.domain.runs.service import completion_payload, result_ext


def test_mock_results_are_watermarked() -> None:
    item = {"dopant": "Ti"}
    assert result_ext(item, is_mock=True)["watermark"] == "MOCK — NOT PHYSICAL"
    assert completion_payload(1, is_mock=True)["watermark"] == "MOCK"


def test_ml_potential_results_are_not_watermarked() -> None:
    item = {"dopant": "Ti"}
    assert result_ext(item, is_mock=False) == {"dopant": "Ti", "material": "MgH2+Ti", "property": "substitution_energy"}
    assert completion_payload(1, is_mock=False) == {"status": "completed", "results": 1}
