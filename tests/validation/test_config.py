import pytest

from rf.validation import config


def test_validation_config_loads_with_official_values_carried_over():
    cfg = config.load()
    n = cfg["national"]
    # Values copied from the official plan must match it exactly.
    assert (n["q_max"], n["r_max"], n["hac_lags"], n["trim"]) == (8, 8, 8, 0.15)
    assert (n["bootstrap_draws"], n["seed"], n["min_regime_share"]) == (1999, 20261212, 0.20)
    assert n["report_weeks"] == [1, 2, 4, 8] and n["horizon_weeks"] == 8


def test_digest_is_stable_and_detects_edits(tmp_path):
    copy = tmp_path / "p.toml"
    copy.write_bytes(config.PATH.read_bytes())
    assert config.digest(copy) == config.digest()
    copy.write_bytes(copy.read_bytes().replace(b"horizon_weeks = 8", b"horizon_weeks = 9"))
    assert config.digest(copy) != config.digest()


def test_impossible_values_fail(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_bytes(config.PATH.read_bytes().replace(b"trim = 0.15", b"trim = 0.6"))
    with pytest.raises(ValueError):
        config.load(bad)
