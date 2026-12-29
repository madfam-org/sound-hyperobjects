"""Synthetic fixtures only. No download or recording is needed in CI."""
import copy
import io
import json
import unittest
import wave

import numpy as np

from analysis import decode, extract, pcm
from sources import ROOT, check_credit, check_source, provenance, read_lock, verify_audio
from synthesis import fields, fit, oscillators


def fixture(samples, width):
    b = io.BytesIO()
    with wave.open(b, 'wb') as w:
        w.setparams((1, width, 48000, 0, 'NONE', ''))
        data = (samples*(2**(width*8-1)-1)).astype('<i4').view('u1').reshape(-1, 4)
        w.writeframes(data[:, :width].tobytes())
    return b.getvalue()


class TestImport(unittest.TestCase):
    def test_overlap_fit_improves_a_sweep_without_adding_oscillators(self):
        t = np.arange(23579)/44100
        phase = 2*np.pi*(200*t+2000*t**2)
        x = (.43*np.minimum(t*100, 1)[:, None] *
             np.stack([np.sin(phase), np.sin(phase+.3)], axis=1))
        args = (x, 512, 20, [], 440, x, 8)
        initial, before = oscillators(*args, passes=0)
        refined, after = oscillators(*args)
        # Nine radix-64 characters per stereo oscillator. Only levels and phases change.
        for a, b in zip(initial['rows'], refined['rows'], strict=True):
            self.assertEqual(len(a), len(b))
            for k in range(0, len(a), 9):
                self.assertEqual(a[k:k+3], b[k:k+3])
        self.assertLess(np.linalg.norm(x-after), .5*np.linalg.norm(x-before))
        self.assertLess(np.linalg.norm(x-after), .012*np.linalg.norm(x))

    def test_empty_transient_layer_does_not_invent_a_signal(self):
        x = np.zeros((731, 1))
        controls, prediction = oscillators(x, 128, 7, [], 440, x, 0)
        self.assertEqual(controls['events'], [])
        np.testing.assert_array_equal(prediction, x)

    def test_stereo_fit_is_deterministic_and_keeps_the_chosen_interval(self):
        t = np.arange(9121)/44100
        phase = 2*np.pi*(280*t + 1700*t**2)
        envelope = np.minimum(1, t*50)*np.exp(-4*t)
        # Swept partials, an isolated impulse and an asymmetric stereo pair.
        x = .45*envelope[:, None]*np.stack([np.sin(phase), np.sin(phase+.7)], axis=1)
        x[4003:4006, 0] += .48
        wav = io.BytesIO()
        with wave.open(wav, 'wb') as w:
            w.setparams((2, 2, 44100, 0, 'NONE', ''))
            w.writeframes((x*32767).astype('<i2').tobytes())
        raw = wav.getvalue()
        self.assertEqual(decode(raw)[0].shape, (len(t), 2))
        modes, attack, settings, a = extract(raw)
        a.update(start_frame=83, end_frame=8922)
        nodes = fit(raw, a, modes, settings['hz'], attack)
        self.assertEqual(nodes, fit(raw, a, modes, settings['hz'], attack))
        long, short, bursts, bands, contour, end = nodes
        n = a['end_frame']-a['start_frame']
        self.assertEqual(contour['params']['samples'], n)
        self.assertEqual(len(contour['params']['levels']), 2*((n+31)//32))
        self.assertTrue(all(len(r) == 144 for r in bands['params']['rows']))
        for node, limit in ((long, 40), (short, 20)):
            self.assertTrue(all(len(row) % 9 == 0 and len(row) <= 9*limit
                                for row in node['params']['rows']))
        self.assertTrue(bursts['params']['events'])
        self.assertEqual(end['inputs']['attacks'], bursts['id'])
        self.assertEqual(end['params']['reference_hz'], settings['hz'])

    def test_reject_unrepresentable_controls_and_unapproved_rates(self):
        for value in [-1, 64]:
            with self.assertRaises(ValueError):
                fields([value], 1)
        raw = fixture(np.sin(np.arange(4800)/10), 2)
        modes, attack, settings, a = extract(raw)
        with self.assertRaisesRegex(ValueError, '44100'):
            fit(raw, a, modes, settings['hz'], attack)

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
