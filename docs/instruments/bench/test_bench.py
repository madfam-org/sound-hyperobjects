"""All fixtures are generated impulses or single tones. No original recordings."""

import csv
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from scipy.io import wavfile

from . import meter, plan, session, study


def wav(x, rate=48000):
    stream = io.BytesIO()
    wavfile.write(stream, rate, x)
    return stream.getvalue()


def signal(hz=440, rate=48000):
    return 0.5 * np.sin(np.arange(rate, dtype=float) * (2 * np.pi * hz / rate))


class Signal(unittest.TestCase):
    def test_mono_stereo_and_rate(self):
        for rate in (24000, 44100, 48000, 96000, 192000):
            x = signal(rate=rate)
            meta, mid = meter.acquire(wav((x * 32768).astype(np.int16), rate))
            self.assertEqual(meta["channels"], 1)
            self.assertEqual(meta["frames"], rate)
            self.assertAlmostEqual(meta["peak_dbfs"], -6.02, places=1)
            z = meter.tone(mid, [440], "jet")
            self.assertLess(abs(z["blind_delta_cents"]), 1)
            self.assertLess(abs(z["near_delta_cents"]), 1)
            self.assertEqual("limited-bandwidth" in meta["flags"], rate < 44100)
        x = signal()
        meta, mid = meter.acquire(wav(np.column_stack([x, -x]).astype("float32")))
        self.assertIn("left-channel", meta["flags"])
        self.assertLess(abs(meter.tone(mid, [440], "jet")["blind_delta_cents"]), 1)

    def test_file_and_pcm_identity(self):
        x = (signal() * 32000).astype(np.int16)
        a, _ = meter.acquire(wav(x))
        b, _ = meter.acquire(wav(x.astype(np.int32) * 65536))
        self.assertNotEqual(a["sha256"], b["sha256"])
        self.assertEqual(a["pcm_sha256"], b["pcm_sha256"])

    def test_catch_bad_takes(self):
        x = signal()
        bad = [
            ("size", b""),
            ("invalid-wav", b"not audio"),
            ("invalid-wav", wav(x)[:-16]),
            ("resolution", wav(np.full(48000, 128, dtype=np.uint8))),
            ("rate", wav(signal(rate=16000), 16000)),
            ("duration", wav(x[:1200])),
            ("duration", wav(np.tile(x, 31))),
            ("channels", wav(np.column_stack([x, x, x]))),
            ("silent-or-dc", wav(np.zeros_like(x))),
            ("silent-or-dc", wav(np.ones_like(x) / 2)),
            ("clipped", wav(x * 2)),
            ("non-finite", wav(np.full_like(x, np.nan))),
            ("insufficient-signal", wav(np.r_[np.zeros(17000), x[:31000]])),
        ]
        for reason, data in bad:
            with (
                self.subTest(reason=reason),
                self.assertRaisesRegex(meter.Unsuitable, reason),
            ):
                meter.acquire(data)

    def test_blind_estimate_has_no_target(self):
        _, mid = meter.acquire(wav(signal()))
        a = meter.tone(mid, [440], "jet")
        b = meter.tone(mid, [220], "jet")
        event = meter.tone(mid, [], "jet")
        self.assertEqual(a["blind_hz"], b["blind_hz"])
        self.assertEqual(b["blind_hz"], event["blind_hz"])
        self.assertGreater(b["blind_delta_cents"], 1199)
        self.assertIsNone(b["near_hz"])
        self.assertIsNone(event["blind_delta_cents"])
        self.assertIsNone(event["near_hz"])

    def test_matching_signal_and_fixed_player_boundary(self):
        x = signal()
        _, mid = meter.acquire(wav(x))
        net = {
            "origin": {"slug": "flute"},
            "ports": [{"note": 69, "sources": [0]}],
            "systems": [{"hz": 440, "law": "jet", "colour": "main"}],
        }
        sent = []

        def send(data):
            sent.append(data)
            return x

        metrics = meter.assess(send, net, 0, 0.68, mid)
        self.assertEqual(len(sent), 1)
        self.assertEqual(
            sent[0],
            {
                "port": 0,
                "settings": {
                    "velocity": 0.68,
                    "rate": 48000,
                    "seconds": 1.6,
                    "live": False,
                    "calibration": 1,
                },
            },
        )
        self.assertEqual(metrics["overlap"], 1)
        self.assertEqual(metrics["source_t90_ms"], metrics["model_t90_ms"])
        self.assertEqual(metrics["rise_window_ms"], 1000)
        self.assertEqual(metrics["level_db"], 0)
        self.assertEqual(metrics["bands_db"], 0)
        self.assertEqual(metrics["review"], "")
        _, wrong = meter.acquire(wav(signal(580)))
        self.assertIn("source-blind", meter.assess(send, net, 0, 0.68, wrong)["review"])
        self.assertEqual(sent[0], sent[1])


class WindLinks(unittest.TestCase):
    def test_plan_links_keep_exact_browser_timings(self):
        def first(ms):
            _, rows = plan.schedule(["pan-flute"], [0], [68], 1, ms)
            return rows[0]

        immediate = first(0)
        timed = first(400)
        self.assertTrue(timed["lab"].endswith("?port=0&air=400#pan-flute"))
        self.assertTrue(timed["practice"].endswith("port=0&view=inspect&air=400"))
        finer = first(401)
        self.assertEqual(finer["air_rise_ms"], 401)
        self.assertEqual(finer["lab"], immediate["lab"])
        self.assertEqual(finer["practice"], immediate["practice"])
        self.assertEqual(timed["studio"], immediate["studio"])


class Sessions(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.guitar = plan.instrument("classical-guitar")

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.folder = self.root / "session"
        for module in (plan, session):
            context = patch.object(module, "instrument", return_value=self.guitar)
            context.start()
            self.addCleanup(context.stop)

    def make(self):
        count = plan.create(self.folder, ["classical-guitar"], [62], [32, 68, 84], 2)
        self.assertEqual(count, 6)
        manifest, rows, _ = plan.read_plan(self.folder)
        r = rows[0]
        self.assertEqual(
            (r["part"], r["resonators"], r["nodes"]),
            ("fret_2", "string_4", "element_62"),
        )
        self.assertEqual(manifest["models"]["classical-guitar"]["status"], "unmeasured")
        return [self.folder / "takes" / slot["file"] for slot in rows]

    def test_reject_invalid_instructions(self):
        for slots, efforts, repeats in [
            ([-1], [70], 1),
            ([120], [70], 1),
            ([True], [70], 1),
            ([1, 1], [70], 1),
            ([5], [0], 1),
            ([5], [101], 1),
            ([5], [80, 80], 1),
            ([5], [60], 0),
        ]:
            with self.assertRaises(ValueError):
                plan.create(self.folder, ["classical-guitar"], slots, efforts, repeats)
        self.assertFalse(self.folder.exists())
        for n in (-1, 1, 2001):
            with self.assertRaises(ValueError):
                plan.create(self.folder, ["classical-guitar"], [62], [68], 1, n)
        with self.assertRaises(ValueError):
            plan.external(Path(__file__).parent / "takes")
        with self.assertRaises(ValueError):
            plan.schedule(["classical-guitar", "oud"], [1], [70], 1)
        with self.assertRaises(ValueError):
            plan.schedule(["../other"], None, [70], 1)

    def test_missing_duplicate_wrong_pitch_and_unreadable(self):
        files = self.make()
        files[0].write_bytes(b"broken")
        files[1].write_bytes(wav(np.zeros(48000)))
        x = (signal(164.82) * 32000).astype(np.int16)
        files[2].write_bytes(wav(x))
        files[3].write_bytes(wav(x.astype(np.int32) * 65536))
        files[4].write_bytes(wav(signal(311.12)))
        report = self.root / "result"
        summary = session.compare(self.folder, report)
        self.assertEqual(
            summary["counts"],
            {"compared": 2, "rejected": 2, "duplicate": 1, "missing": 1},
        )
        self.assertEqual(summary["pitch_review"], 1)
        self.assertEqual(summary["specimen_verification"], "unverified")
        self.assertEqual(sorted(summary["unspecified_setup"]), sorted(plan.SETUP))
        with (report / "measurements.csv").open(encoding="utf-8-sig") as f:
            entries = list(csv.DictReader(f))
        self.assertEqual(entries[3]["same_as"], files[2].name)
        self.assertEqual(entries[2]["review"], "")
        self.assertIn("source-blind", entries[4]["review"])
        self.assertEqual(len(list(report.iterdir())), 2)
        with self.assertRaises(ValueError):
            session.compare(self.folder, report)

    def test_refuse_mixed_session_or_stale_model(self):
        files = self.make()
        other = files[0].parent / "other.wav"
        other.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "Unscheduled"):
            session.compare(self.folder, self.root / "out")
        other.unlink()
        files[0].symlink_to(self.folder / "setup.json")
        with self.assertRaisesRegex(ValueError, "ordinary files"):
            session.compare(self.folder, self.root / "out")
        path = self.folder / "plan.json"
        original = path.read_bytes()
        plan_doc = json.loads(original)
        plan_doc["models"]["classical-guitar"]["program_sha256"] = "0" * 64
        path.write_bytes(plan.encode(plan_doc))
        with self.assertRaisesRegex(ValueError, "Stale plan"):
            plan.read_plan(self.folder)
        path.write_bytes(original)
        (self.folder / "schedule.csv").write_text("altered")
        with self.assertRaisesRegex(ValueError, "Schedule"):
            plan.read_plan(self.folder)


class Study(unittest.TestCase):
    def test_archive_integrity_precedes_decode(self):
        record = next(r for r in study.sources() if "member" in r)
        with tempfile.TemporaryDirectory() as root:
            p = Path(root).resolve()
            (p / record["cache"]).write_bytes(b"wrong archive")
            with self.assertRaisesRegex(ValueError, "Archive changed"):
                study.load(p, record, {})

    def test_cache_is_opt_in_and_pinned(self):
        record = next(r for r in study.sources() if "member" not in r)
        with (
            tempfile.TemporaryDirectory() as root,
            patch.object(study, "sources", return_value=[record]),
            patch.object(
                study.subprocess, "check_output", return_value=b"incorrect"
            ) as fetch,
        ):
            p = Path(root).resolve()
            with self.assertRaisesRegex(ValueError, "Unexpected bytes"):
                study.fetch(p)
            file = p / record["cache"]
            self.assertFalse(file.exists())
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(b"local")
            with self.assertRaisesRegex(ValueError, "Unexpected local"):
                study.fetch(p)
            self.assertEqual(file.read_bytes(), b"local")
            self.assertEqual(fetch.call_count, 1)

    def test_ranges_and_rank(self):
        bass = next(
            r
            for r in study.sources()
            if r["instrument"] == "reed-organ" and r["midi"] == 36
        )
        program, _ = plan.instrument("reed-organ")
        row = study.assignment(bass, program["instrument"])
        self.assertEqual((row["port"], row["rank_index"]), (0, 1))
        _, series = plan.schedule(["reed-organ"], [0], [50], 1, 1400)
        self.assertEqual(series[0]["air_rise_ms"], 1400)
        pipe = next(
            r
            for r in study.sources()
            if r["instrument"] == "pan-flute" and r["midi"] == 55
        )
        program, _ = plan.instrument("pan-flute")
        row = study.assignment(pipe, program["instrument"])
        self.assertEqual((row["port"], row["status"]), (None, "outside"))
