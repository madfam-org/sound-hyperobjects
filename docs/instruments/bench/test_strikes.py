import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from . import strikes as s


def peak(user, written, measured):
    return {
        "creator": user,
        "label_midi": written,
        "strongest_hz": 440 * 2 ** ((measured - 69) / 12),
    }


class StrikeTests(unittest.TestCase):
    def test_every_title_and_dynamic(self):
        rows = s.sources()
        self.assertEqual(len(rows), 146)
        notes = {(r["creator"], r["title"]): s.label(r) for r in rows}
        self.assertEqual(len(notes), len(rows))
        for source, key, effort in [
            (("atonia", "53.wav"), 53, 68),
            (("Komponist", "vibnot06.wav"), 71, 68),
            (("stomachache", "F-low-1.WAV"), 53, 68),
            (("stomachache", "c#2.WAV"), 61, 68),
            (("stomachache", "F-hi-2.WAV"), 65, 68),
            (("stamperadam", "G#2 hard.wav"), 44, 84),
            (("stamperadam", "C3 soft.wav"), 48, 32),
            (("stamperadam", "C5 med.wav"), 72, 68),
            (("juancamiloorjuela", "Low Intesity D4.wav"), 62, 32),
            (("cabled_mess", "Glockenspiel_26_bb3_03"), 58, 68),
        ]:
            self.assertEqual(notes[source], (key, effort))

    def test_absolute_label_survives_a_strong_overtone(self):
        reg = s.registers([peak("atonia", 59, 83)])["atonia"]
        self.assertEqual(reg, {"octaves": 0, "usable": True, "within_two": 0})

    def test_choose_one_register_and_report_the_outlier(self):
        rows = [peak("stamperadam", 48, n) for n in [60, 61, 72]]
        reg = s.registers(rows)["stamperadam"]
        self.assertEqual(reg, {"octaves": 1, "usable": True, "within_two": 2})
        row = dict(rows[-1], instrument="xylophone", aligned_frames=14000)
        net = {"ports": [{"note": n, "controls": {}} for n in (72, 60)]}
        _, info = s.assignment(row, reg, net)
        self.assertEqual(
            (info["midi"], info["port"], info["disagreement"], info["status"]),
            (60, 1, 1, "matched"),
        )
        _, info = s.assignment(row, reg, {"ports": net["ports"][:1]})
        self.assertIsNone(info["port"])
        self.assertEqual(info["status"], "outside")

    def test_tied_register_never_uses_the_graph_to_break_the_tie(self):
        notes = [peak("stomachache", 53, n) for n in [53, 53, 57, 57]]
        reg = s.registers(notes)["stomachache"]
        self.assertFalse(reg["usable"])
        _, info = s.assignment(
            dict(notes[0], instrument="marimba", aligned_frames=50000),
            reg,
            {"ports": [{"note": 53, "controls": {}}]},
        )
        self.assertEqual(info["status"], "ambiguous-register")
        self.assertIsNone(info["port"])

    def test_no_truncated_tail(self):
        for window, minimum in [("early", 13536), ("full", 39360)]:
            self.assertFalse(s.eligible({"aligned_frames": minimum - 1}, window))
            self.assertTrue(s.eligible({"aligned_frames": minimum}, window))
        self.assertTrue(all(x is None for x in s.scores(None, {}, {}, None).values()))

    def test_one_source_one_pair_per_window(self):
        row = {
            "status": "matched",
            "port": 0,
            "instrument": "vibraphone",
            "disagreement": 1,
            "aligned_frames": 15000,
        }
        for window in s.WINDOWS:
            for model, vals in [("current", (3, 4, 0.51)), ("previous", (5, 4, 0.62))]:
                for metric, value in zip(s.mallets.METRICS, vals, strict=True):
                    row[f"{model}_{window}_{metric}"] = value
        m = s.block(
            [
                row,
                dict(row, aligned_frames=47000),
                dict(row, status="outside", port=None),
            ]
        )
        self.assertEqual(m["total"], 3)
        self.assertEqual(m["early"]["pairs"], 2)
        self.assertEqual(m["early"]["positions"], 1)
        self.assertEqual(m["early"]["bands_db"]["improved"], 2)
        self.assertEqual(m["early"]["level_db"]["ties"], 2)
        self.assertEqual(m["early"]["overlap"]["improved"], 0)
        self.assertEqual(m["full"]["pairs"], 1)
        self.assertEqual(m["full"]["disagreements"], 1)

    def test_refuse_changed_member_before_decode(self):
        with tempfile.TemporaryDirectory() as folder:
            file = Path(folder) / "single.wav"
            file.write_bytes(b"changed")
            with patch.object(s.meter, "decode") as inspect:
                with self.assertRaisesRegex(ValueError, "Archive member changed"):
                    s.decode(file, {"size": 7}, s.digest(b"initial"))
                inspect.assert_not_called()

    def test_duplicate_and_missing_receipts(self):
        raw = s.sources()
        rows = [dict(r, sha256=s.digest(r["sound"].encode())) for r in raw]
        self.assertEqual(len(s.receipts(rows)), len(rows))
        with self.assertRaisesRegex(ValueError, "Missing or duplicate"):
            s.receipts(rows[:-1])
        rows[-1]["sha256"] = rows[0]["sha256"]
        with self.assertRaisesRegex(ValueError, "Repeated or invalid"):
            s.receipts(rows)

    def test_require_same_player_even_for_external_replay(self):
        with (
            patch.object(s, "versions", return_value={"player/audio.mjs": "0" * 64}),
            self.assertRaisesRegex(ValueError, "Use the player"),
        ):
            s.fingerprints()

    def test_changed_rights_or_credits(self):
        r = s.sources()[0]
        part = r["member"].split(".")[1].split("_")[0]
        row = {
            "uploader": r["creator"],
            "title": r["title"],
            "license": "https://creativecommons.org/publicdomain/zero/1.0/",
        }
        metadata = {part: {r["sound"]: row}}
        s.credit(r, metadata)
        for key in row:
            with (
                self.subTest(key=key),
                self.assertRaisesRegex(ValueError, "Licence or credit"),
            ):
                s.credit(r, {part: {r["sound"]: {**row, key: "unknown"}}})

    def test_complete_offline_report_and_denominators(self):
        with patch.object(s.clip, "shot", side_effect=AssertionError("offline")):
            report = s.check()
        rows = s.read_rows(s.HOME)
        self.assertEqual(report["total"], 146)
        self.assertEqual(len(rows), 146)
        self.assertEqual(sum(report["status"].values()), 146)
        for name in s.WINDOWS:
            compared = [
                r for r in rows if r["status"] == "matched" and s.eligible(r, name)
            ]
            summary = report[name]
            self.assertEqual(len(compared), summary["pairs"])
            self.assertEqual(
                summary["positions"],
                len({(r["instrument"], r["port"]) for r in compared}),
            )
            for metric in s.mallets.METRICS:
                self.assertLessEqual(
                    summary[metric]["improved"] + summary[metric]["ties"], len(compared)
                )
        self.assertLessEqual(report["full"]["pairs"], report["early"]["pairs"])

    def test_no_unpaired_scores_or_repeated_pcm(self):
        cases = s.read_rows(s.HOME)
        duplicate = [dict(r) for r in cases]
        duplicate[1]["pcm_sha256"] = duplicate[0]["pcm_sha256"]
        with self.assertRaisesRegex(ValueError, "Repeated or invalid pcm_sha256"):
            s.distinct(duplicate)
        row = next(r for r in cases if r["status"] == "matched")
        row["current_early_overlap"] = ""
        with self.assertRaisesRegex(ValueError, "Partial or unexpected comparison"):
            s.snapshot(cases, b"")

    def test_aggregate_must_be_reproduced_from_rows(self):
        with tempfile.TemporaryDirectory() as folder:
            where = Path(folder)
            (where / "snapshot.json").write_bytes(
                (s.HOME / "snapshot.json").read_bytes()
            )
            raw = (s.HOME / "measurements.csv").read_bytes()
            (where / "measurements.csv").write_bytes(raw + b"\n")
            with self.assertRaisesRegex(ValueError, "Unexpected strike results"):
                s.check(where)
