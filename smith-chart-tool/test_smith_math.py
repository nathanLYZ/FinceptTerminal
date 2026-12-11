"""Basic numerical checks for Smith chart math."""

from __future__ import annotations

import unittest

import numpy as np

from lessons import LESSONS
from schematic import demo_topologies, steps_to_elements
from smith_math import (
    design_l_section,
    gamma_to_z,
    metrics_from_z,
    sweep_matching_network,
    zin_after_matching,
    z_to_gamma,
)
from workspace import build_session, load_session, match_steps_from_json, save_session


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

    def test_matching_sweep_near_center(self) -> None:
        z0 = 50.0
        freq = 100e6
        z = 25 + 40j
        sols = design_l_section(z, z0, freq)
        steps = sols[0].steps
        zin = zin_after_matching(z, steps, freq)
        m = metrics_from_z(zin, z0)
        self.assertLess(m.gamma_mag, 0.05)
        sweep = sweep_matching_network(z, steps, z0, freq, span_ratio=0.4)
        center_idx = int(np.argmin(np.abs(sweep.freq_hz - freq)))
        self.assertLess(sweep.s11_db[center_idx], -20.0)
        self.assertIsNotNone(sweep.bw_vswr2_hz)

    def test_session_roundtrip(self) -> None:
        import tempfile
        from pathlib import Path

        sols = design_l_section(25 + 40j, 50.0, 100e6)
        session = build_session(
            title="demo",
            author="tester",
            notes="unit test",
            z0=50.0,
            freq_mhz=100.0,
            load_r=25.0,
            load_x=40.0,
            show_admittance=False,
            show_vswr=True,
            steps=sols[0].steps,
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "demo.smith.json"
            save_session(path, session)
            loaded = load_session(path)
            steps = match_steps_from_json(loaded["steps"])
            self.assertEqual(len(steps), len(sols[0].steps))
            self.assertEqual(loaded["title"], "demo")


if __name__ == "__main__":
    unittest.main()
