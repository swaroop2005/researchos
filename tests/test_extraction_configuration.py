from server.infra.config import Settings


def test_extraction_defaults_to_terra_without_changing_other_model_tiers() -> None:
    settings = Settings(_env_file=None)

    assert settings.tier_extraction == "gpt-5.6-terra"
    assert settings.tier_reasoning == "gpt-5.6-sol"
    assert settings.tier_fast == "gpt-5.6-luna"
