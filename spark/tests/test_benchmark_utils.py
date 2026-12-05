from spark.benchmarks.benchmark_utils import make_test_fixture, safe_efficiency, safe_speedup, sequential_aggregate


def test_fixture_is_deterministic_and_bounded():
    assert make_test_fixture(20) == make_test_fixture(20)
    assert len(make_test_fixture(20)) == 20


def test_sequential_aggregate_has_expected_groups():
    rows = [("Lahore", "pm25", 10.0, 1), ("Lahore", "pm25", 20.0, 2), ("Karachi", "pm10", 5.0, 3)]
    result = sequential_aggregate(rows)
    assert result[("Lahore", "pm25")] == (2, 30.0, 20.0)
    assert result[("Karachi", "pm10")] == (1, 5.0, 5.0)


def test_speedup_and_efficiency_guard_invalid_values():
    assert safe_speedup(4.0, 2.0) == 2.0
    assert safe_speedup(0.0, 2.0) is None
    assert safe_efficiency(2.0, 2) == 1.0
    assert safe_efficiency(None, 2) is None
