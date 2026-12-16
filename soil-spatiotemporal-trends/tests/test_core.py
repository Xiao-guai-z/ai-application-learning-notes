import importlib.util
import math
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "soil-spatiotemporal-trends" / "scripts" / "soil_trends.py"
SPEC = importlib.util.spec_from_file_location("soil_trends", SCRIPT)
soil = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(soil)


class TrendCoreTests(unittest.TestCase):
    def test_linear_increase_and_decrease(self):
        years = np.arange(2009, 2015)
        up = np.array([1.0, 3.0, 5.0, 7.0, 9.0, 11.0])[:, None]
        slope = soil.pairwise_slopes(up, years)
        _, z, p = soil.mann_kendall(up)
        self.assertAlmostEqual(slope[0], 2.0)
        self.assertGreater(z[0], 0)
        self.assertLess(p[0], 0.01)
        self.assertEqual(int(soil.classify(slope, p, 0.01)[0]), 1)
        self.assertEqual(int(soil.classify(-slope, p, 0.01)[0]), -1)

    def test_constant_series_is_not_significant(self):
        x = np.full((7, 3), 7.2)
        _, z, p = soil.mann_kendall(x)
        self.assertTrue(np.all(z == 0))
        self.assertTrue(np.allclose(p, 1.0))

    def test_tie_correction_matches_definition(self):
        # [1, 1, 1, 2, 3]: one tied group of three observations.
        x = np.array([[1], [1], [1], [2], [3]], dtype=float)
        s, _, _ = soil.mann_kendall(x)
        # Seven positive, no negative pairs; three tied pairs inside the triplet.
        self.assertEqual(int(s[0]), 7)
        n = 5
        tie_term = 3 * 2 * (2 * 3 + 5)
        variance = (n * (n - 1) * (2 * n + 5) - tie_term) / 18
        expected_z = (7 - 1) / math.sqrt(variance)
        self.assertAlmostEqual(float(soil.mann_kendall(x)[1][0]), expected_z)


if __name__ == "__main__":
    unittest.main()
