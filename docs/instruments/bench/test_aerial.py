import json
import subprocess
import unittest
from pathlib import Path

import numpy as np

from design.electronics import Aerial, beat

from . import aerial
from .plan import instrument


class AerialTests(unittest.TestCase):
    def test_credits_and_moving_sound_inventory(self):
        summary = aerial.check()
        self.assertEqual((summary["files"], summary["regions"]), (6, 28))
        self.assertEqual(
            summary["windows"],
            summary["below"] + summary["in_range"] + summary["above"],
        )
        self.assertGreater(summary["windows"], 2800)
        self.assertGreater(summary["below"], 0)

    def test_silence_and_touching_regions(self):
        x = np.zeros((4 * 44100, 2))
        with self.assertRaisesRegex(ValueError, "Empty"):
            list(aerial.regions(x))
        x[:4410] = 0.25
        x[3 * 44100 :] = 1
        self.assertEqual(
            [(a, b) for a, b, *_ in aerial.regions(x)], [(0, 100), (3000, 4000)]
        )
        data = (aerial.HOME / "regions.csv").read_bytes()
        with self.assertRaisesRegex(ValueError, "counts"):
            aerial.verify(b"\n".join(data.splitlines()[:-1]))

    def test_player_against_the_capacitance_solution_between_ports(self):
        program, _ = instrument("theremin")
        net = program["instrument"]
        dimensions = net["properties"]
        aerial_rod = Aerial.rod(
            dimensions["aerial_mm"] * 0.001, dimensions["rod_mm"] * 0.0005
        )
        _, _, solve = beat(aerial_rod, carrier=dimensions["oscillator_hz"])
        trials = json.loads(
            subprocess.check_output(
                ["node", Path(__file__).with_name("aerial.mjs")],
                input=json.dumps(program).encode(),
                timeout=60,
            )
        )
        self.assertEqual(
            [(x["from"], x["to"], x["ms"]) for x in trials],
            [(0, 60, 100), (60, 0, 2400), (33, 45, 1000), (45, 33, 1000)],
        )
        for trial in trials:
            start, end = (
                net["ports"][trial[key]]["controls"]["distance_mm"]
                for key in ("from", "to")
            )
            distance, pitch = np.array(trial["samples"]).T
            expected = start + (end - start) * 0.5 * (
                1 - np.cos(np.linspace(0, np.pi, 384))
            )
            np.testing.assert_allclose(distance, expected, rtol=0, atol=1.0e-9)
            exact = np.array([solve(d * 0.001) for d in expected])
            cents = np.abs(1200 * np.log2(pitch / exact))
            self.assertLess(cents.max(), 0.005)
            self.assertTrue(np.all(np.diff(pitch) * (start - end) > 0))
