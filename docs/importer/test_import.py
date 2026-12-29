"""Synthetic fixtures only. No download or recording is needed in CI."""
import copy
import io
import json
import unittest
import wave

import numpy as np

from analysis import extract, pcm
from sources import ROOT, check_credit, check_source, provenance, read_lock, verify_audio


def fixture(samples, width):
    b = io.BytesIO()
    with wave.open(b, 'wb') as w:
        w.setparams((1, width, 48000, 0, 'NONE', ''))
        data = (samples*(2**(width*8-1)-1)).astype('<i4').view('u1').reshape(-1, 4)
        w.writeframes(data[:, :width].tobytes())
    return b.getvalue()


class TestImport(unittest.TestCase):
    def test_locked_provenance_replays_byte_for_byte(self):
        rows = read_lock().values()
        for library in ('FSD50K', 'VSCO 2 CE'):
            row = next(r for r in rows if r['provenance']['library'] == library)
            graph = json.loads((ROOT/row['slug']/'sound.graph.json').read_bytes())
            expected = graph['meta']['provenance']
            actual = provenance(row, expected['analysis'])
            self.assertEqual(json.dumps(actual), json.dumps(expected))

    def test_known_peaks_and_decay(self):
        t = np.arange(48000)/48000
        signal = .6*np.sin(2*np.pi*440*t) + .25*np.sin(2*np.pi*880*t)
        for width in (2, 3):
            raw = fixture(signal*np.exp(-6.9*t), width)
            modes, attack, preview, a = extract(raw)
            self.assertAlmostEqual(preview['hz'], 440, delta=1)
            self.assertAlmostEqual(modes[1]['ratio'], 2, delta=.01)
            self.assertAlmostEqual(modes[0]['t60_s'], 1, delta=.25)
            self.assertLess(preview['noise'], .05)
            self.assertEqual(a['source_frames'], len(signal))
            self.assertEqual(extract(raw), (modes, attack, preview, a))

    def test_silence_and_truncated_file(self):
        silent = fixture(np.zeros(4800), 2)
        with self.assertRaises(ValueError):
            extract(silent)
        with self.assertRaises(ValueError):
            pcm(silent[:-7])

    def test_decline_missing_wrong_or_relabelled_sources(self):
        rows = read_lock().values()
        fsd = next(r for r in rows if r['provenance']['library'] == 'FSD50K')
        for field, bad in [('licence', 'CC-BY-NC-4.0'), ('creator', ''), ('member', '../test.wav'),
                           ('url', 'https://example.org'), ('sha256', 'invalid'), ('revision', 'latest')]:
            row = copy.deepcopy(fsd)
            row['provenance'][field] = bad
            with self.assertRaises(ValueError):
                check_source(row)
        p = fsd['provenance']
        with self.assertRaises(ValueError):
            verify_audio(p, b'different audio')
        mismatch = {p['id']: {'license': 'CC-BY-NC-4.0', 'uploader': p['creator']}}
        with self.assertRaises(ValueError):
            check_credit(p, {'dev': mismatch, 'eval': mismatch})


if __name__ == '__main__':
    unittest.main()
