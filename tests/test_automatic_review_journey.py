"""Independent CLI journeys for the automatic exercise-review checkpoint.

Prescriptions are synthetic coach-authored drafts; they do not prove the
quality of an AI coach's selection or the user's performed training.
"""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from workout_coach.lib.coach_context import coach_context

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / "workout-coach/scripts/read_tracker.py"
PUBLISHER = ROOT / "workout-coach/scripts/publish_week.py"


class AutomaticReviewJourney(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        for person in ("person_a", "person_b"):
            shutil.copytree(ROOT / "tests/fixtures" / person, self.root / person)
        self.env = {**os.environ, "WORKOUT_TRACKER_ROOT": str(self.root)}

    def cli(self, script, *args):
        return subprocess.run([sys.executable, str(script), *args], env=self.env,
                              text=True, capture_output=True)

    def snapshot(self, person, today, start):
        result = self.cli(READER, "--person", person, "--today", today,
                          "--weekly", "--for-coach", "--sessions", "1",
                          "--week-start", start)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    @staticmethod
    def draft(snapshot, exercise="Dumbbell Bicep Curl", outcome=None):
        week = snapshot["weekly_plan"]
        doc = {key: week[key] for key in ("as_of", "week_start", "week_end")}
        doc["sessions"] = [{"id": "one", "type": "Full Body", "duration_min": 40,
                            "exercises": [{"name": exercise, "sets": [{"reps": 10}]}]}]
        if outcome:
            doc["exercise_review"] = {"reviewed_on": week["as_of"], "outcome": outcome,
                                      "reason": "Selection reviewed for the current goal."}
        return doc

    def publish(self, person, snapshot, draft, source="--draft"):
        snap = self.root / "snapshot.json"
        data = self.root / "draft.json"
        snap.write_text(json.dumps(snapshot), encoding="utf-8")
        data.write_text(json.dumps(draft), encoding="utf-8")
        return self.cli(PUBLISHER, "--person", person, "--tracker", str(snap), source, str(data))

    def test_initial_review_due_later_and_person_isolation(self):
        first = self.snapshot("person_a", "2026-05-17", "2026-05-18")
        self.assertEqual(first["weekly_plan"]["exercise_review"]["state"], "initial")
        self.assertTrue(first["weekly_plan"]["exercise_review"]["required"])
        missing = self.publish("person_a", first, self.draft(first))
        self.assertEqual(missing.returncode, 2)
        self.assertIn("exercise_review", missing.stderr)
        saved = self.publish("person_a", first, self.draft(first, outcome="kept"))
        self.assertEqual(saved.returncode, 0, saved.stderr)

        second = self.snapshot("person_a", "2026-05-24", "2026-05-25")
        self.assertEqual(second["weekly_plan"]["exercise_review"]["state"], "not_due")
        self.assertEqual(second["weekly_plan"]["exercise_review"]["next_review_on"], "2026-06-28")
        self.assertEqual(self.publish("person_a", second, self.draft(second)).returncode, 0)
        other = self.snapshot("person_b", "2026-05-24", "2026-05-25")
        self.assertEqual(other["weekly_plan"]["exercise_review"]["state"], "initial")

        due = self.snapshot("person_a", "2026-06-28", "2026-06-29")
        self.assertEqual(due["weekly_plan"]["exercise_review"]["state"], "due")
        unchanged = self.publish("person_a", due, self.draft(due, outcome="changed"))
        self.assertEqual(unchanged.returncode, 2)
        changed = self.publish("person_a", due, self.draft(due, "Cable Bicep Curl", "changed"))
        self.assertEqual(changed.returncode, 0, changed.stderr)
        later = self.snapshot("person_a", "2026-07-05", "2026-07-06")
        self.assertEqual(later["weekly_plan"]["exercise_review"]["state"], "not_due")
        self.assertEqual(later["weekly_plan"]["exercise_review"]["last_reviewed_on"], "2026-06-28")

    def test_deferred_review_stays_due_next_week(self):
        snapshot = self.snapshot("person_a", "2026-05-17", "2026-05-18")
        draft = self.draft(snapshot, outcome="deferred")
        result = self.publish("person_a", snapshot, draft)
        self.assertEqual(result.returncode, 0, result.stderr)
        following = self.snapshot("person_a", "2026-05-24", "2026-05-25")
        self.assertTrue(following["weekly_plan"]["exercise_review"]["required"])
        self.assertEqual(following["weekly_plan"]["exercise_review"]["state"], "initial")

    def test_incomplete_earlier_history_is_not_treated_as_certain_absence(self):
        folder = self.root / "plans/person_a/weekly"
        folder.mkdir(parents=True)
        (folder / "2026-05-04-r0001-bad.json").write_text("{", encoding="utf-8")
        snapshot = self.snapshot("person_a", "2026-05-17", "2026-05-18")
        status = snapshot["weekly_plan"]["exercise_review"]
        self.assertEqual(status["state"], "initial")
        self.assertTrue(status["history_incomplete"])
        self.assertTrue(status["required"])

    def test_more_sessions_alone_do_not_prove_an_exercise_change(self):
        first = self.snapshot("person_a", "2026-05-17", "2026-05-18")
        saved = self.publish("person_a", first, self.draft(first, outcome="kept"))
        self.assertEqual(saved.returncode, 0, saved.stderr)
        due = self.snapshot("person_a", "2026-06-28", "2026-06-29")
        due["weekly_plan"]["session_count"] = 2
        draft = self.draft(due, outcome="changed")
        duplicate = copy.deepcopy(draft["sessions"][0])
        duplicate["id"] = "two"
        draft["sessions"].append(duplicate)
        result = self.publish("person_a", due, draft)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no working exercise", result.stderr)

    def test_revisiting_and_amending_week_preserves_review(self):
        snapshot = self.snapshot("person_a", "2026-05-17", "2026-05-18")
        draft = self.draft(snapshot, outcome="kept")
        created = self.publish("person_a", snapshot, draft)
        self.assertEqual(created.returncode, 0, created.stderr)
        revisit = self.snapshot("person_a", "2026-05-20", "2026-05-18")
        self.assertFalse(revisit["weekly_plan"]["exercise_review"]["required"])
        replacement = copy.deepcopy(draft["sessions"][0])
        replacement["exercises"][0]["sets"][0]["reps"] = 11
        amended = self.publish("person_a", revisit, {"replacements": [replacement]}, "--amend")
        self.assertEqual(amended.returncode, 0, amended.stderr)
        record = json.loads(Path(json.loads(amended.stdout)["prescription_path"]).read_text())
        self.assertEqual(record["prescription"]["exercise_review"], draft["exercise_review"])

    def test_coach_does_not_receive_derived_cross_exercise_starting_loads(self):
        raw = {
            "rotation_candidates": {
                "derivation": "weight from unrelated machine",
                "target_reps": 10, "novelty_discount": 0.85, "compound_cap": 0.5,
                "candidates": [{"exercise": "Chest Press Machine", "pattern": "CHEST/Push",
                                "load_kg": 50, "unit": "kg", "ref": "Incline Chest Press Machine",
                                "ref_e1rm_kg": 100, "ref_last": "2026-05-01",
                                "transfer": 1.0, "confidence": "medium", "load_basis": "like_for_like"}],
                "previously_performed": [{"exercise": "Cable Chest Press",
                                           "last_logged": "2025-01-01",
                                           "eligibility": "requires_context_review"}],
            },
            "next_dose": {"exercises": [{"exercise": "Cable Chest Press", "load_kg": 20,
                                          "equipment_context": {"gym": "Gym A", "machine": "Cable A"}}]},
        }
        saved = copy.deepcopy(raw)
        compact = coach_context(raw)
        self.assertEqual(raw, saved)
        self.assertEqual(compact["next_dose"], saved["next_dose"])
        rotation = compact["rotation_candidates"]
        self.assertNotIn("derivation", rotation)
        self.assertNotIn("novelty_discount", rotation)
        self.assertNotIn("target_reps", rotation)
        candidate = rotation["candidates"][0]
        self.assertEqual(candidate["exercise"], "Chest Press Machine")
        self.assertEqual(candidate["load_basis"], "effort_based")
        for field in ("load_kg", "ref", "ref_e1rm_kg", "ref_last", "transfer", "confidence"):
            self.assertNotIn(field, candidate)
        self.assertEqual(rotation["previously_performed"], saved["rotation_candidates"]["previously_performed"])
        self.assertIn("effort-based", rotation["starting_load_guidance"])


if __name__ == "__main__":
    unittest.main()
