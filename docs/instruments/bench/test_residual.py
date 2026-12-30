import unittest

from . import residual as r


def probes(count=20):
    rows = []
    for i in range(count):
        pitch = 53 + i % 4
        row = {
            "model": "flute",
            "group": str(pitch),
            "midi": str(pitch),
            "id": str(i),
            "port": str(i % 4),
            "relation": "direct",
        }
        for k in r.t.TAGS:
            row[k + "_bands_db"] = "6"
            row[k + "_level_db"] = "3"
            row[k + "_overlap"] = "0.85"
            row[k + "_pitch_cents"] = "0"
        row["current_bands_db"] = "5.5"
        rows.append(row)
    return rows


class ResidualTests(unittest.TestCase):
    def test_check_inclusive_thresholds_and_new_pitch_miss(self):
        rows = probes()
        for i, row in enumerate(rows):
            if i < 4:
                row["current_bands_db"] = "7"
            row["current_level_db"] = "3.15"
            row["current_overlap"] = "0.845"
        self.assertEqual(r.assessment(rows, True)["failed"], [])
        rows[4]["current_bands_db"] = "6"
        rows[1]["current_pitch_cents"] = ""
        self.assertEqual(r.assessment(rows, True)["failed"], ["bands", "pitch"])
        rows[1]["previous_pitch_cents"] = "-55"
        self.assertEqual(r.assessment(rows, True)["failed"], ["bands"])

    def test_one_pitch_cannot_dominate(self):
        rows = probes(40)
        for i, row in enumerate(rows):
            if i < 32:
                row["midi"] = row["group"] = "49"
            else:
                row["current_bands_db"] = "7"
        check = r.assessment(rows, True)
        self.assertEqual(check["failed"], ["groups"])
        self.assertEqual(check["bands_db"]["update"]["groups_improved"], 1)

    def test_recheck_uses_difference_of_medians(self):
        rows = probes(5)
        for row, a, b in zip(rows, [2, 3, 4, 10, 15], [1, 2, 5, 12, 14], strict=True):
            row["previous_bands_db"] = str(a)
            row["current_bands_db"] = str(b)
        self.assertEqual(r.assessment(rows, False)["failed"], ["change"])

    def test_paired_rows_cannot_be_reassigned(self):
        rows = probes()
        with self.assertRaisesRegex(ValueError, "Different observations"):
            r.join(rows, r.table(rows[::-1]), development=True)
        with self.assertRaisesRegex(ValueError, "Use evaluation"):
            r.publish(b"", b"changed", None)
