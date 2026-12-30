import io
import unittest

import numpy as np

from . import rates


class ExportTests(unittest.TestCase):
    def test_shared_filter_keeps_time_and_rejects_aliases(self):
        for fs in (48000, *rates.RATES):
            t = np.arange(fs // 10) / fs
            x = np.sin(2 * np.pi * 8000 * t)
            hf = np.sin(2 * np.pi * 32000 * t) if fs > 48000 else np.zeros_like(x)
            actual = rates.common(np.column_stack((x, hf)), fs)[60:4740]
            expected = np.sin(2 * np.pi * 8000 * np.arange(60, 4740) / 48000)
            np.testing.assert_allclose(actual[:, 0], expected, atol=2e-5)
            self.assertLess(np.max(abs(actual[:, 1])), 2e-5)

    def test_cannot_score_a_truncated_or_unpaired_export(self):
        with self.assertRaisesRegex(ValueError, "24-bit"):
            rates.decode(io.BytesIO(b"RIFF"), 48000)
        data = (rates.HOME / "pairs.csv").read_bytes()
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            rates.verify(b"\n".join(data.splitlines()[:-1]))
        with self.assertRaisesRegex(ValueError, "gesture"):
            rates.verify(data.replace(b",96000,", b",192000,", 1))

    def test_same_positions_for_both_rates_and_both_players(self):
        for group in rates.check().values():
            self.assertEqual(group["positions"], 207)
            self.assertEqual(group["snr_db"]["improved"], 207)
            self.assertGreater(group["snr_db"]["current_worst"], 50)
            self.assertGreater(group["overlap"]["current_worst"], 0.99998)
