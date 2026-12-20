"""Numeric edge cases exercised through the installed operation registry."""

import math

import pytest


@pytest.mark.parametrize(
    "command, args",
    [
        ("gcd", [2.9, 4]),
        ("lcm", [3, -1.2]),
        ("factorial", [-0.1]),
        ("is_prime", [13.2]),
        ("prime_factors", [9.4]),
        ("digit_sum", [12.4]),
        ("is_odd", [2.5]),
        ("is_even", [1.5]),
        ("fibonacci", [5.1]),
        ("permutations", [5, 1.5]),
        ("combinations", [5.5, 3]),
        ("binomial", [4, 1.2]),
        ("mod_power", [3, 4.2, 5]),
        ("mod_inverse", [3.5, 11]),
        ("round", [5.2, 1.5]),
        ("next_prime", [1.5]),
        ("nth_prime", [1.3]),
        ("prime_count", [5.2]),
        ("is_perfect_square", [4.1]),
        ("reverse_number", [2.3]),
        ("euler_phi", [10.5]),
    ],
)
def test_integer_operations_never_truncate(operations, command, args):
    with pytest.raises(ValueError, match="integer"):
        operations.execute_operation(command, *args)


@pytest.mark.parametrize(
    "command, args, expected",
    [
        ("factorial", [4.0], 24),
        ("lcm", [0, 0], 0),
        ("lcm", [8, 0, 0], 0),
        ("lcm", [-7], 7),
        ("gcd", [-7], 7),
        ("is_coprime", [8, 15], True),
        ("is_coprime", [6, 15], False),
        ("is_perfect_square", [100000000000000020000000000000001], 1),
        ("power", [3, 40], 12157665459056928801),
        ("sum", [1e16, 1, -1e16], 1),
        ("sum", [10**30, 1], 10**30 + 1),
        ("mean", [1e16, 3, -1e16], 1),
    ],
)
def test_exact_arithmetic(operations, command, args, expected):
    assert operations.execute_operation(command, *args) == expected


@pytest.mark.parametrize(
    "command, args",
    [
        ("add", ["apple", "pie"]),
        ("multiply", ["apple", 3]),
        ("add", [True, 3]),
        ("multiply", ["$missing", 2]),
        ("max", ["abc", "def"]),
        ("product", ["hi", 2]),
        ("add", [float("inf"), 1]),
        ("divide", [1, float("nan")]),
        ("kwh_to_joules", [True]),
    ],
)
def test_invalid_numeric_input(operations, command, args):
    with pytest.raises(ValueError, match="number|variable"):
        operations.execute_operation(command, *args)


@pytest.mark.parametrize(
    "command,args,expected",
    [
        ("pythagorean", [3e200, 4e200], 5e200),
        ("distance", [0, 0, 3e200, 4e200], 5e200),
        ("distance3d", [0, 0, 0, 3e200, 4e200, 0], 5e200),
        ("distance", [0, 0, 3e-200, 4e-200], 5e-200),
        ("distance3d", [0, 0, 0, 3e-200, 4e-200, 12e-200], 13e-200),
        ("area_triangle_heron", [3e90, 4e90, 5e90], 6e180),
        ("area_triangle_heron", [5e-90, 3e-90, 4e-90], 6e-180),
        ("area_triangle_heron", [1e-200, 1e200, 1e200], 0.5),
        ("area_triangle_heron", [1, 1e-10, 1], 5e-11),
        ("area_triangle_heron", [1, 1, math.nextafter(2.0, 1.0)], 2**-26),
        ("complex_magnitude", [3e200, 4e200], 5e200),
        ("geometric_mean", [1e200, 1e200], 1e200),
        ("geometric_mean", [1e-200, 1e-200], 1e-200),
        ("variance", [10**16, 10**16 + 2], 2),
        ("std_dev", [10**16, 10**16 + 2], math.sqrt(2)),
        ("pop_variance", [10**16, 10**16 + 2], 1),
        ("median", [1e308, 1e308], 1e308),
        ("median", [-1.3e308, -1.1e308], -1.2e308),
        ("median", [5e-324, 5e-324], 5e-324),
        ("percentile", [25, -1e308, 1e308], -5e307),
        ("percentile", [75, -1e308, 1e308], 5e307),
        ("std_dev", [-1e-190, 1e-190], 1.414213562373095e-190),
        ("std_dev", [-1e220, 1e220], 1.414213562373095e220),
        ("stdev", [-1e154, 1e154], 1.414213562373095e154),
        ("pop_std_dev", [-1e-215, 1e-215], 1e-215),
        ("pop_std_dev", [-1e308, 1e308], 1e308),
        ("pop_std_dev", [-5e-324, 5e-324], 5e-324),
        ("normal_pdf", [0, 0, 1e308], 3.989422804014327e-309),
        ("normal_pdf", [1e308, -1e308, 1e308], 5.3990966513188e-310),
        ("normal_pdf", [4e-299, 0, 1e-300], 1.4632702508383032e-48),
        ("normal_cdf", [1e308, -1e308, 1e308], 0.9772498680518208),
        ("normal_cdf", [-1e308, 1e308, 1e308], 0.02275013194817921),
    ],
)
def test_avoid_intermediate_overflow_and_cancellation(operations, command, args, expected):
    assert operations.execute_operation(command, *args) == pytest.approx(expected, rel=1e-12, abs=0)


def test_describe_large_values_avoids_unrepresentable_intermediates(operations):
    summary = operations.execute_operation("describe_data", -1e308, 1e308)
    fields = dict(line.split(": ", 1) for line in summary.splitlines())
    assert float(fields["Std Dev"]) == 1e308
    assert float(fields["50% (Median)"]) == 0
    assert float(fields["25%"]) == -5e307
    assert float(fields["75%"]) == 5e307
    same = operations.execute_operation("describe_data", 1e308, 1e308)
    assert float(dict(line.split(": ", 1) for line in same.splitlines())["Mean"]) == 1e308


@pytest.mark.parametrize("sides", [(1, 1, 2), (8, 5, 2), (1, 0, 1), (2, 3, -1)])
def test_heron_rejects_degenerate_or_nonpositive_edges(operations, sides):
    with pytest.raises(ValueError, match="triangle|positive"):
        operations.execute_operation("area_triangle_heron", *sides)


@pytest.mark.parametrize(
    "command,args",
    [
        ("correlation", [3, 1, 1, 1, 4, 5, 6]),
        ("ttest", [3, 3, 3, 3]),
        ("skewness", [5, 5, 5]),
        ("kurtosis", [1, 1, 1, 1]),
    ],
)
def test_undefined_statistics_give_actionable_error(operations, command, args):
    with pytest.raises(ValueError, match="constant|variation|deviation"):
        operations.execute_operation(command, *args)


@pytest.mark.parametrize(
    "command, value, expected",
    [
        ("feet_to_meters", 1, 0.3048),
        ("inches_to_meters", 1, 0.0254),
        ("miles_to_kilometers", 1, 1.609344),
        ("pounds_to_kilograms", 1, 0.45359237),
        ("pounds_to_grams", 1, 453.59237),
        ("ounces_to_grams", 1, 28.349523125),
        ("gallons_to_liters", 1, 3.785411784),
        ("quarts_to_liters", 4, 3.785411784),
        ("fluid_ounces_to_milliliters", 1, 29.5735295625),
        ("square_feet_to_square_meters", 1, 0.09290304),
        ("acres_to_square_meters", 1, 4046.8564224),
        ("mph_to_mps", 1, 0.44704),
        ("mph_to_kph", 1, 1.609344),
    ],
)
def test_conversion_uses_exact_definition_both_ways(operations, command, value, expected):
    source, target = command.split("_to_")
    assert operations.execute_operation(command, value) == pytest.approx(expected, rel=1e-13)
    assert operations.execute_operation(f"{target}_to_{source}", expected) == pytest.approx(
        value, rel=1e-13
    )


@pytest.mark.parametrize("offset, step", [(10**16, 2), (0, 1e144), (0, 1e-132)])
def test_statistics_keep_variation_across_units(operations, offset, step):
    # Two observations move in exact opposite directions. Their mean can
    # be between adjacent floats, even when the observations are exact.
    x = [offset, offset + step]
    y = x[::-1]
    run = operations.execute_operation
    assert run("correlation", 2, *x, *y) == -1
    assert run("covariance", 2, *x, *y) == pytest.approx(-step * step / 2, abs=0)
    assert run("linear_regression", 2, *x, *y) == pytest.approx(
        (-1, 2 * offset + step, -1, 0, 0), abs=0
    )
    assert run("zscore", x[0], *x) == pytest.approx(-math.sqrt(0.5))
    assert run("ttest", x[0], *x) == pytest.approx((1, 0.5))


def test_statistics_use_both_scales_and_retain_small_terms(operations):
    run = operations.execute_operation
    assert run("covariance", 3, 1e120, 2e120, 3e120, 3e-120, 1e-120, 2e-120) == pytest.approx(-0.5)
    assert run("zscore", 1.2, 1e18, -1e18, 1, 1, 2) == pytest.approx(
        0.4 * math.sqrt(2) * 1e-18, rel=1e-14, abs=0
    )
    assert run("skewness", 1e-132, 2e-132, 3e-132) == pytest.approx(0, abs=1e-14)
    assert run("kurtosis", -1e144, 1e144, 0, 0) == pytest.approx(-1)
    slope, intercept, r, p, error = run("linear_regression", 4, 0, 1, 2, 3, 2, 4, 3, 5)
    assert (slope, intercept, r, p, error) == pytest.approx((0.8, 2.3, 0.8, 0.2, math.sqrt(0.18)))


@pytest.mark.parametrize("command", ["linear_regression", "correlation"])
def test_constant_series_cannot_determine_correlation(operations, command):
    with pytest.raises(ValueError, match="constant|vary"):
        operations.execute_operation(command, 3, 1, 2, 3, 0, 0, 0)
