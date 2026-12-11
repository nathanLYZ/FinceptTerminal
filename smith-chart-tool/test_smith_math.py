"""Basic numerical checks for Smith chart math."""

from __future__ import annotations

import unittest

from lessons import LESSONS
from schematic import demo_topologies, steps_to_elements
from smith_math import (
    design_l_section,
    gamma_to_z,
    metrics_from_z,
    z_to_gamma,
)


class SmithMathTests(unittest.TestCase):
    def test_matched_load(self) -> None:
        m = metrics_from_z(50 + 0j, 50)
        self.assertAlmostEqual(m.gamma_mag, 0.0, places=10)
        self.assertAlmostEqual(m.vswr, 1.0, places=8)
        self.assertGreater(m.return_loss_db, 100)

    def test_gamma_roundtrip(self) -> None:
        z = 25 + 40j
        g = z_to_gamma(z, 50)
        z2 = gamma_to_z(g, 50)
        self.assertAlmostEqual(z2.real, z.real, places=8)
        self.assertAlmostEqual(z2.imag, z.imag, places=8)

    def test_open_and_short(self) -> None:
        short = z_to_gamma(0 + 0j, 50)
        self.assertAlmostEqual(short.real, -1.0, places=8)
        open_g = z_to_gamma(1e12 + 0j, 50)
        self.assertAlmostEqual(abs(open_g), 1.0, places=5)
        self.assertAlmostEqual(open_g.real, 1.0, places=4)

    def test_l_section_reaches_match(self) -> None:
        z0 = 50.0
        freq = 100e6
        z = 25 + 40j
        sols = design_l_section(z, z0, freq)
        self.assertTrue(sols)
        for sol in sols:
            zn = sol.zn_final
            self.assertAlmostEqual(zn.real, 1.0, places=5)
            self.assertAlmostEqual(zn.imag, 0.0, places=5)

    def test_lessons_and_schematic_helpers(self) -> None:
        self.assertGreaterEqual(len(LESSONS), 6)
        self.assertTrue(all(lesson.title and lesson.body for lesson in LESSONS))
        demos = demo_topologies()
        self.assertGreaterEqual(len(demos), 4)
        sols = design_l_section(25 + 40j, 50.0, 100e6)
        elements = steps_to_elements(sols[0].steps)
        self.assertEqual(len(elements), len(sols[0].steps))


if __name__ == "__main__":
    unittest.main()
