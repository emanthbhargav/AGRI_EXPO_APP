"""UT-01: soil moisture conversion, clamp and invalid calibration."""

from farmloop.domain.rules import soil_percent, soil_reading


def test_ut01_soil_conversion_linear_clamped_and_either_polarity():
    assert soil_percent(3000, 3000, 1400) == 0.0
    assert soil_percent(1400, 3000, 1400) == 100.0
    assert abs(soil_percent(2200, 3000, 1400) - 50.0) < 1e-9
    # Outside the calibrated span clamps to 0..100.
    assert soil_percent(3500, 3000, 1400) == 0.0
    assert soil_percent(800, 3000, 1400) == 100.0
    # Inverted polarity works as long as separation is sufficient.
    assert abs(soil_percent(2200, 1400, 3000) - 50.0) < 1e-9
    assert soil_percent(1400, 1400, 3000) == 0.0
    assert soil_percent(3000, 1400, 3000) == 100.0
    # Out-of-span clamps too.
    assert soil_percent(1300, 1400, 3000) == 0.0
    assert soil_percent(3100, 1400, 3000) == 100.0


def test_ut01_soil_reading_rounds_and_flags_out_of_range_raw():
    assert soil_reading(2200, 3000, 1400) == {
        "raw": 2200, "pct": 50.0, "valid": True,
    }
    assert soil_reading(2050, 3000, 1400) == {
        "raw": 2050, "pct": 59.4, "valid": True,
    }
    # Valid raw boundaries and percent clamping.
    assert soil_reading(500, 3000, 1400) == {
        "raw": 500, "pct": 100.0, "valid": True,
    }
    assert soil_reading(4000, 3000, 1400) == {
        "raw": 4000, "pct": 0.0, "valid": True,
    }
    # Rails/out-of-range raw values are invalid and report pct 0.
    for raw in (0, 499, 4001, 4095):
        result = soil_reading(raw, 3000, 1400)
        assert result == {"raw": raw, "pct": 0, "valid": False}


def test_ut01_soil_invalid_calibration_is_rejected():
    # Separation < 300 counts is an invalid calibration pair.
    assert soil_percent(2000, 2000, 1900) is None
    assert soil_percent(1000, 1000, 1000) is None
    result = soil_reading(1840, 2000, 1900)
    assert result == {"raw": 1840, "pct": 0, "valid": False}
