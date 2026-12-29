"""Synthetic fixtures only. No download or recording is needed in CI."""
import copy
import io
import json
import unittest
import wave

import numpy as np

from analysis import decode, extract, pcm
from sources import (CALIBRATIONS, ROOT, TEXTURE_SEEDS, check_credit, check_source, provenance,
                     read_lock, verify_audio)
from synthesis import (BINS, compensate_levels, decompose, estimate, fields, fit, noise,
                       quantized_mix, refine_together)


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
        simple = estimate(*args, passes=0)
        layered = estimate(*args)
        initial, before = simple.quantize(simple.coeff)
        refined, after = layered.quantize(layered.coeff)
        # Nine radix-64 characters per stereo oscillator. Only levels and phases change.
        for a, b in zip(initial['rows'], refined['rows'], strict=True):
            self.assertEqual(len(a), len(b))
            for k in range(0, len(a), 9):
                self.assertEqual(a[k:k+3], b[k:k+3])
        self.assertLess(np.linalg.norm(x-after), .5*np.linalg.norm(x-before))
        self.assertLess(np.linalg.norm(x-after), .012*np.linalg.norm(x))

    def test_joint_refinement_tracks_stereo_texture_without_changing_frequencies(self):
        t = np.arange(24576)/44100
        phase = 2*np.pi*(410*t+2800*t*t)
        x = np.random.default_rng(86).normal(size=(len(t), 2))*.1
        x[:, 0] += .24*np.sin(phase)
        x[:, 1] += .23*np.sin(phase+.8)
        x *= np.exp(-3*t)[:, None]
        layers, error = [], x.copy()
        for n, limit, minimum in ((2048, 40, 18), (512, 20, 8), (128, 7, 0)):
            layer = estimate(error, n, limit, [], 440, x, minimum, short_floor=.4)
            layers.append(layer)
            error -= layer.quantize(layer.coeff)[1]
        initial, before = quantized_mix(x, layers, [layer.coeff for layer in layers])
        fitted, after = refine_together(x, layers, CALIBRATIONS['joint-v1'])
        np.testing.assert_array_equal(before, error)
        self.assertLess(np.linalg.norm(after), .75*np.linalg.norm(before))
        # Stereo rows store three frequency digits and six level/phase digits.
        # In the short bank each active frame also starts with its three-digit ID.
        for previous, updated in zip(initial, fitted, strict=True):
            key = 'events' if 'events' in previous else 'rows'
            header = 3 if key == 'events' else 0
            for a, b in zip(previous[key], updated[key], strict=True):
                self.assertEqual(len(a), len(b))
                self.assertEqual(a[:header], b[:header])
                for k in range(header, len(a), 9):
                    self.assertEqual(a[k:k+3], b[k:k+3])
        controls, residual = decompose(x, [], 440, calibration='joint-v1')
        self.assertEqual(fitted, controls)
        np.testing.assert_array_equal(after, residual)

    def test_pursuit_allocates_the_same_peak_budget_to_broadband_attacks(self):
        t = np.arange(8192)/44100
        x = np.random.default_rng(83422).normal(size=(len(t), 1))*.11
        x *= np.exp(-6*t)[:, None]
        original, before = decompose(x, [], 440, calibration='joint-v1')
        adaptive, after = decompose(x, [], 440, calibration='pursuit-v1')
        self.assertLess(np.linalg.norm(after), .9*np.linalg.norm(before))
        # The first layer sees the same input in both cases. Later layers
        # see a different residual and must stay under their per-frame caps.
        self.assertEqual(list(map(len, original[0]['rows'])), list(map(len, adaptive[0]['rows'])))
        self.assertNotEqual(original[0], adaptive[0])
        self.assertTrue(all(len(r) <= 40*6 for r in adaptive[0]['rows']))
        self.assertTrue(all(len(r) <= 20*6 for r in adaptive[1]['rows']))
        self.assertTrue(all(3 < len(r) <= 3+7*6 for r in adaptive[2]['events']))
        again, residual = decompose(x, [], 440, calibration='pursuit-v1')
        self.assertEqual(adaptive, again)
        np.testing.assert_array_equal(after, residual)

    def test_longer_refinement_keeps_the_same_graph_contract(self):
        x = np.random.default_rng(52).normal(0, .024, (2703, 2))
        for name in ('joint-v2', 'pursuit-v2'):
            params, residual = decompose(x, [], 440, calibration=name)
            self.assertLess(np.linalg.norm(residual), np.linalg.norm(x))
            self.assertEqual(CALIBRATIONS[name].passes, 38)
            self.assertEqual([p['window'] for p in params[:2]], [2048, 512])
            self.assertTrue(all(len(r) <= 40*9 for r in params[0]['rows']))
            self.assertTrue(all(len(r) <= 20*9 for r in params[1]['rows']))
            self.assertTrue(all(3 < len(r) <= 3+7*9 for r in params[2]['events']))

    def test_calibration_is_opt_in_and_known(self):
        row = copy.deepcopy(next(iter(read_lock().values())))
        row.pop('calibration', None)
        row.pop('texture_seed', None)
        row.pop('high_band_compensation', None)
        check_source(row)
        for method in CALIBRATIONS:
            check_source({**row, 'calibration': method})
        with self.assertRaisesRegex(ValueError, 'unknown calibration'):
            check_source({**row, 'calibration': 'unknown'})
        check_source({**row, 'calibration': 'joint-v2', 'high_band_compensation': True})
        for value in (False, 'yes', 1):
            with self.assertRaisesRegex(ValueError, 'unknown high band compensation'):
                check_source({**row, 'calibration': 'joint-v2', 'high_band_compensation': value})

    def test_compensation_preserves_silence_coherence_and_strong_bands(self):
        values = np.broadcast_to(np.arange(64)[:, None, None], (64, 2, 48))
        changed = compensate_levels(values)
        split = BINS.index(181)
        np.testing.assert_array_equal(changed[:, :, :split], values[:, :, :split])
        np.testing.assert_array_equal(changed[:40], values[:40])
        np.testing.assert_array_equal(changed[40:48, :, split:], values[40:48, :, split:]-1)
        np.testing.assert_array_equal(changed[48:63, :, split:], values[48:63, :, split:]-2)
        np.testing.assert_array_equal(changed[63], values[63])
        x = np.random.default_rng(19).normal(0, .002, (4097, 2))
        plain = noise(x)['rows']
        corrected = noise(x, high_band_compensation=True)['rows']
        self.assertNotEqual(plain, corrected)
        self.assertEqual([r[96:] for r in plain], [r[96:] for r in corrected])

    def test_reviewed_noise_seeds_preserve_all_measured_bands(self):
        row = copy.deepcopy(next(iter(read_lock().values())))
        row.pop('calibration', None)
        row.pop('texture_seed', None)
        row.pop('high_band_compensation', None)
        x = np.random.default_rng(11).normal(0, .05, (2049, 2))
        default = noise(x)
        self.assertEqual(default['seed'], 9374)
        for seed in TEXTURE_SEEDS[1:]:
            check_source({**row, 'calibration': 'joint-v1', 'texture_seed': seed})
            self.assertEqual(noise(x, seed), {**default, 'seed': seed})
        for seed in (0, True, 9374, -1, 2**32, float(TEXTURE_SEEDS[1]), 'unlisted'):
            with self.assertRaisesRegex(ValueError, 'unknown texture seed'):
                check_source({**row, 'calibration': 'joint-v1', 'texture_seed': seed})
        with self.assertRaisesRegex(ValueError, 'unknown texture seed'):
            check_source({**row, 'texture_seed': TEXTURE_SEEDS[1]})

    def test_empty_transient_layer_does_not_invent_a_signal(self):
        x = np.zeros((731, 1))
        layer = estimate(x, 128, 7, [], 440, x, 0)
        controls, prediction = layer.quantize(layer.coeff)
        self.assertEqual(controls['events'], [])
        layers, residual = decompose(x, [], 440, calibration='joint-v1')
        self.assertEqual(layers[-1]['events'], [])
        np.testing.assert_array_equal(residual, x)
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
