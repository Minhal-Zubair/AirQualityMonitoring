"""Unit tests for conservative US EPA AQI calculations."""

import unittest

from spark.jobs.m9_aqi import (
    calculate_sub_index,
    calculate_overall_aqi,
    aqi_unavailable_reason,
    truncate_concentration,
)


class TestM9AQI(unittest.TestCase):

    def test_pm25_first_breakpoint(self):
        self.assertEqual(
            calculate_sub_index("pm25", 9.0, "24-hour", "µg/m³"),
            50,
        )

    def test_pm25_truncation(self):
        self.assertEqual(
            truncate_concentration(9.09, 1),
            9.0,
        )

    def test_pm10_truncation(self):
        self.assertEqual(
            truncate_concentration(54.9, 0),
            54,
        )

    def test_pm10_breakpoint(self):
        self.assertEqual(
            calculate_sub_index("pm10", 54.9, "24-hour", "µg/m³"),
            50,
        )

    def test_co_requires_ppm(self):
        self.assertIsNone(
            calculate_sub_index("co", 4.0, "8-hour", "µg/m³")
        )

    def test_co_accepts_ppm(self):
        self.assertEqual(
            calculate_sub_index("co", 4.4, "8-hour", "ppm"),
            50,
        )

    def test_ozone_requires_ppm(self):
        self.assertIsNone(
            calculate_sub_index("o3", 0.04, "8-hour", "µg/m³")
        )

    def test_ozone_one_hour_is_not_supported(self):
        self.assertIsNone(
            calculate_sub_index("o3", 0.15, "1-hour", "ppm")
        )
    def test_no2_requires_ppb(self):
        self.assertIsNone(
            calculate_sub_index("no2", 40, "1-hour", "µg/m³")
        )

    def test_so2_requires_ppb(self):
        self.assertIsNone(
            calculate_sub_index("so2", 30, "1-hour", "µg/m³")
        )

    def test_so2_one_hour_uses_available_breakpoints(self):
        self.assertEqual(
            calculate_sub_index("so2", 400, "1-hour", "ppb"), 232
        )

    def test_wrong_averaging_period_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm25", 20, "1-hour", "µg/m³")
        )

    def test_missing_value_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm25", None, "24-hour", "µg/m³")
        )

    def test_negative_value_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm25", -5, "24-hour", "µg/m³")
        )

    def test_non_finite_value_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm25", float("nan"), "24-hour", "µg/m³")
        )

    def test_boolean_value_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm25", True, "24-hour", "µg/m³")
        )

    def test_unsupported_pollutant_rejected(self):
        self.assertIsNone(
            calculate_sub_index("pm1", 10, "24-hour", "µg/m³")
        )

    def test_overall_aqi_uses_highest_valid_sub_index(self):
        result = calculate_overall_aqi({
            "pm25": {
                "value": 35.4,
                "averaging_period": "24-hour",
                "unit": "µg/m³",
            },
            "pm10": {
                "value": 54,
                "averaging_period": "24-hour",
                "unit": "µg/m³",
            },
        })
        self.assertEqual(result, 100)

    def test_overall_aqi_unavailable_without_valid_average(self):
        result = calculate_overall_aqi({
            "pm25": {
                "value": 20,
                "averaging_period": "1-hour",
                "unit": "µg/m³",
            }
        })
        self.assertIsNone(result)

    def test_unavailable_reason_for_wrong_unit(self):
        self.assertEqual(
            aqi_unavailable_reason("co", "8-hour", "µg/m³"),
            "REQUIRES_UNIT_ppm",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
