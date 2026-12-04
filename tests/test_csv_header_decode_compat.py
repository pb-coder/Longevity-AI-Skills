"""Characterize the distinct dense and periodic CSV read contracts."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from shared import csv_store, csv_store_common, csv_store_dense, person_paths


class DenseHeaderCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = patch.object(person_paths, "WORKOUT_TRACKER_ROOT", Path(self.tmp.name))
        root.start()
        self.addCleanup(root.stop)

    def write(self, path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def test_health_first_duplicate_and_raw_notes(self):
        path = person_paths.health_metrics_csv("Person")
        self.write(path, "Date,VO2max,Notes,VO2max,Notes\n"
                         "2026-01-03,42,007,99,second\n"
                         "not-a-date,1,ignored,2,ignored\n"
                         "2026-01-02,\n")
        rows = csv_store.read_health_metrics("Person")
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["date"], rows[0]["vo2max"], rows[0]["notes"]),
                         ("2026-01-03", 42, "007"))
        self.assertIsNone(rows[1]["vo2max"])
        self.assertIsNone(rows[1]["notes"])

    def test_health_fallback_is_last_header_position_not_last_raw_cell(self):
        path = person_paths.health_metrics_csv("Person")
        self.write(path, "Date,VO2max,Extra\n"
                         "2026-01-03,42,actual note,overwide cell\n"
                         "2026-01-02,43\n")
        rows = csv_store.read_health_metrics("Person")
        self.assertEqual(rows[0]["notes"], "actual note")
        self.assertIsNone(rows[1]["notes"])

    def test_date_remains_positional_even_when_headers_are_reordered(self):
        path = person_paths.health_metrics_csv("Person")
        self.write(path, "VO2max,Date,Notes\n2026-01-03,42,sample\n")
        row = csv_store.read_health_metrics("Person")[0]
        self.assertEqual(row["date"], "2026-01-03")
        self.assertEqual(row["vo2max"], "2026-01-03")

    def test_workout_notes_are_parsed_and_first_duplicate_wins(self):
        path = person_paths.workout_sessions_csv("Person")
        self.write(path, "Date,Notes,Start,Notes,Duration (min)\n"
                         "2026-01-03,007,07:00,second,30\n"
                         "2026-01-02,true,08:00,second,20\n"
                         "bad,1,09:00,ignored,10\n")
        rows = csv_store.read_workout_sessions("Person")
        self.assertEqual(len(rows), 2)
        self.assertEqual((rows[0]["notes"], rows[0]["start"], rows[0]["duration_min"]),
                         (7, "07:00", 30))
        self.assertIs(rows[1]["notes"], True)

    def test_missing_empty_files_and_public_facade(self):
        self.assertIs(csv_store.read_health_metrics, csv_store_dense.read_health_metrics)
        self.assertIs(csv_store.read_workout_sessions, csv_store_dense.read_workout_sessions)
        self.assertEqual(csv_store.read_health_metrics("Person"), [])
        self.write(person_paths.workout_sessions_csv("Person"), "")
        self.assertEqual(csv_store.read_workout_sessions("Person"), [])

    def test_dense_io_seam_remains_patchable(self):
        with patch.object(csv_store_dense, "_read_csv_rows", return_value=(
            ["Date", "VO2max", "Notes"], [["2026-01-01", "42", "sample"]]
        )) as reader:
            self.assertEqual(csv_store_dense.read_health_metrics("Person")[0]["vo2max"], 42)
        reader.assert_called_once()


class PeriodicHeaderCompatibilityTests(unittest.TestCase):
    def test_last_duplicate_custom_parser_and_string_preservation(self):
        seen = []

        def custom(value):
            seen.append(value)
            return f"parsed:{value}"

        header = ["Date", "Start", "Value", "Notes", "Start", "Notes"]
        rows = [["2026-01-03", "first", "5", "first", " 007 ", "last"],
                ["2026-01-02"], ["bad", "ignored"]]
        with patch.object(csv_store_common, "_read_csv_rows", return_value=(header, rows)):
            result = csv_store_common._read_periodic_records(
                Path("unused.csv"), ["start", "value"], ["Date", "Start", "Value", "Notes"],
                string_fields={"start", "value"}, field_parsers={"value": custom},
            )
        self.assertEqual(result, [
            {"date": "2026-01-03", "start": " 007 ", "value": "parsed:5", "notes": "last"},
            {"date": "2026-01-02", "start": None, "value": "parsed:None", "notes": None},
        ])
        self.assertEqual(seen, ["5", None])

    def test_periodic_missing_notes_does_not_fallback_and_laps_have_no_notes(self):
        header, rows = ["Date", "Value", "Extra"], [["2026-01-03", "7", "not notes"]]
        with patch.object(csv_store_common, "_read_csv_rows", return_value=(header, rows)):
            noted = csv_store_common._read_periodic_records(
                Path("unused.csv"), ["value"], ["Date", "Value", "Notes"])
            laps = csv_store_common._read_periodic_records(
                Path("unused.csv"), ["value"], ["Date", "Value"], include_notes=False)
        self.assertIsNone(noted[0]["notes"])
        self.assertNotIn("notes", laps[0])


if __name__ == "__main__":
    unittest.main()
