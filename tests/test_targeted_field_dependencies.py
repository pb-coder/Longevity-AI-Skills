"""Targeted fields preserve full-report results while skipping other analytics."""
import contextlib
import importlib.util
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

from shared import person_paths
from shared.csv_store_profile import _read_profile_cached
from tracker.contracts import TrackerJSON


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "workout-coach/scripts/read_tracker.py"
FIXTURES = ROOT / "tests/fixtures"
SPEC = importlib.util.spec_from_file_location("targeted_field_reader", SCRIPT)
reader = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reader)


class TargetedFieldDependencyTests(unittest.TestCase):
    def run_reader(self, *args, root=FIXTURES):
        stdout, stderr = io.StringIO(), io.StringIO()
        argv = [str(SCRIPT), "--person", "person_a", "--today", "2026-05-17", *args]
        # A real CLI invocation is a fresh process, including its profile cache.
        _read_profile_cached.cache_clear()
        with (mock.patch.object(person_paths, "WORKOUT_TRACKER_ROOT", Path(root)),
              mock.patch.object(sys, "argv", argv), contextlib.redirect_stdout(stdout),
              contextlib.redirect_stderr(stderr)):
            try:
                code = reader.main()
            except SystemExit as exc:
                code = exc.code
        return code, stdout.getvalue(), stderr.getvalue()

    def test_each_field_and_mixed_fields_match_full_reports(self):
        detail = ("--include-rows", "--include-1rm-history", "--include-daily-health")
        for mode in ((), ("--weekly",)):
            with self.subTest(mode=mode):
                code, text, warnings = self.run_reader(*mode, *detail)
                self.assertEqual(code, 0, warnings)
                full = json.loads(text)
                # Exercise the documented contract, including fields normally
                # omitted by compaction when the fixture has no observations.
                for field in TrackerJSON.__annotations__:
                    with self.subTest(field=field):
                        code, text, warnings = self.run_reader(*mode, *detail, "--field", field)
                        self.assertEqual(code, 0, warnings)
                        expected = {field: full[field]} if field in full else {}
                        self.assertEqual(json.loads(text), expected)
                selected = ("nutrition_phase", "next_dose", "sleep_summary", "weekly_plan")
                args = tuple(value for field in selected for value in ("--field", field))
                code, text, warnings = self.run_reader(*mode, *detail, *args)
                self.assertEqual(code, 0, warnings)
                self.assertEqual(json.loads(text), {key: full[key] for key in selected if key in full})

    def test_unrelated_fields_do_not_run_strength_or_session_analytics(self):
        blocked = ("load_exercises_db", "load_pattern_catalog", "estimated_1rm",
                   "build_adherence", "block_payload", "rotation_candidates",
                   "build_next_dose", "build_monthly_sessions", "swim_summary", "sleep_summary")
        with contextlib.ExitStack() as stack:
            for name in blocked:
                stack.enter_context(mock.patch.object(reader, name, side_effect=AssertionError(name)))
            code, text, errors = self.run_reader("--weekly", "--field", "nutrition_phase",
                                                 "--field", "observation_coverage")
        self.assertEqual(code, 0, errors)
        self.assertIn("observation_coverage", json.loads(text))

    def test_independent_strength_fields_skip_coupled_block_and_progression(self):
        blocked = ("estimated_1rm", "build_next_dose", "block_payload", "rotation_candidates")
        for field in ("weekly_volume_per_muscle", "stale_exercises", "unknown_exercises",
                      "exercise_fit", "adherence", "last_session_type_reason"):
            with self.subTest(field=field), contextlib.ExitStack() as stack:
                for name in blocked:
                    stack.enter_context(mock.patch.object(reader, name, side_effect=AssertionError(name)))
                code, _, errors = self.run_reader("--weekly", "--field", field)
                self.assertEqual(code, 0, errors)

    def test_dated_nutrition_keeps_e1rm_dependency_without_running_gate(self):
        with (mock.patch.object(reader, "estimated_1rm", wraps=reader.estimated_1rm) as estimate,
              mock.patch.object(reader, "compute_session_recommendation",
                                side_effect=AssertionError("unrequested gate"))):
            code, _, errors = self.run_reader("--field", "nutrition_phase")
        self.assertEqual(code, 0, errors)
        estimate.assert_called_once()

    def test_weekly_profile_errors_and_priority_warnings_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            person = Path(tmp) / "person_a"
            shutil.copytree(FIXTURES / "person_a", person)
            (person / "data/coach_profile.json").write_text('{"goals":[{"type":"invalid"}]}')
            code, _, errors = self.run_reader("--weekly", "--field", "bodyweight_latest", root=tmp)
            self.assertEqual(code, 2)
            self.assertIn("supported type", errors)
            (person / "data/coach_profile.json").unlink()
            with (person / "data/profile.csv").open("a") as profile:
                profile.write("muscle_priority_tiers,unknown_muscle:grow\n")
            code, _, errors = self.run_reader("--weekly", "--field", "bodyweight_latest", root=tmp)
            self.assertEqual(code, 0)
            self.assertIn("unrecognised", errors)


if __name__ == "__main__":
    unittest.main()
