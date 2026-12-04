"""Previously logged exercises are options, not proven fits or load targets."""
from datetime import date
from pathlib import Path
import unittest

from workout_coach.lib.blocks import load_pattern_catalog, rotation_candidates
from workout_coach.lib.coach_context import coach_context
from workout_coach.lib.extract import load_exercises_db


_DB_PATH = Path(__file__).resolve().parents[1] / "shared" / "exercises-database.md"
_DB = load_exercises_db(_DB_PATH)
_CATALOG = load_pattern_catalog(_DB)
_TODAY = date(2026, 8, 2)


def _row(day, exercise, *, notes="", set_role=None):
    return {"date": day, "exercise": exercise, "kg": 20, "reps": 10,
            "notes": notes, "set_role": set_role}


class ReintroductionCandidatesTests(unittest.TestCase):
    def test_coach_novel_choices_do_not_depend_on_estimated_sibling_load(self):
        rows = [_row("2026-05-01", "Flat Barbell Bench Press")]
        ref = {"Flat Barbell Bench Press": {"current_e1rm_kg": 80,
                                             "last_date": "2026-05-01"}}
        without = rotation_candidates(rows, _DB, _CATALOG, {}, date(2026, 5, 17))
        with_ref = rotation_candidates(rows, _DB, _CATALOG, ref, date(2026, 5, 17))
        pattern = "CHEST/Horizontal Push (Compound)"

        def names(payload, field):
            return [item["exercise"] for item in payload[field] if item["pattern"] == pattern]

        # The full legacy report can retain its historical load-based rank.
        self.assertNotEqual(names(without, "candidates"), names(with_ref, "candidates"))
        left = coach_context({"rotation_candidates": without})["rotation_candidates"]
        right = coach_context({"rotation_candidates": with_ref})["rotation_candidates"]
        self.assertEqual(names(left, "candidates"), names(right, "candidates"))
        self.assertNotIn("coach_candidates", left)
        for option in left["candidates"]:
            self.assertEqual(option["eligibility"], "requires_context_review")
            self.assertNotIn("load_kg", option)
            self.assertIn(option["load_basis"], ("bodyweight", "effort_based"))
        chest = [option for option in left["candidates"] if option["pattern"] == pattern]
        self.assertGreater(len({option["equipment"] for option in chest}), 1)

        first = chest[0]["exercise"]
        restricted = rotation_candidates(rows, _DB, _CATALOG, ref,
                                         date(2026, 5, 17), exclude={first})
        coach = coach_context({"rotation_candidates": restricted})["rotation_candidates"]
        self.assertNotIn(first, names(coach, "candidates"))

    def test_used_choices_remain_separate_from_novel_and_require_context(self):
        rows = [
            _row("2026-04-04", "Dumbbell Row"),
            _row("2026-04-04", "Dumbbell Row"),  # two sets on one day
            _row("2026-05-04", "Dumbbell Row"),
            _row("2026-07-30", "Chest Supported Row Machine"),
        ]
        result = rotation_candidates(rows, _DB, _CATALOG, {}, _TODAY)
        old = {item["exercise"]: item for item in result["previously_performed"]}
        self.assertIn("Dumbbell Row", old)
        self.assertIn("Chest Supported Row Machine", old)
        self.assertNotIn("Dumbbell Row", {c["exercise"] for c in result["candidates"]})
        self.assertEqual(old["Dumbbell Row"]["last_logged"], "2026-05-04")
        self.assertEqual(old["Dumbbell Row"]["logged_days"], 2)
        self.assertEqual(old["Dumbbell Row"]["eligibility"], "requires_context_review")
        self.assertNotIn("load_kg", old["Dumbbell Row"])

    def test_exclusions_and_unknown_or_future_work_are_not_reported_as_history(self):
        rows = [
            _row("2026-04-01", "Dumbbell Row"),
            _row("2026-08-03", "Chest Supported Row Machine"),
            _row("not-a-date", "Cable Seated Row"),
            _row("2026-07-01", "Barbell Row", notes="(warmup)"),
            _row("2026-07-01", "Yoga"),
        ]
        result = rotation_candidates(rows, _DB, _CATALOG, {}, _TODAY,
                                     exclude={"DUMBBELL ROW"})
        old = {item["exercise"] for item in result.get("previously_performed", [])}
        self.assertFalse(old)

    def test_future_log_does_not_suppress_novel_choice_on_historical_read(self):
        names = ["Dumbbell Row", "Cable Seated Row"]
        catalog = {name.lower(): _CATALOG[name.lower()] for name in names}
        rows = [_row("2026-07-01", "Cable Seated Row"),
                _row("2026-08-03", "Dumbbell Row")]
        result = rotation_candidates(rows, _DB, catalog, {}, _TODAY)
        self.assertIn("Dumbbell Row", {c["exercise"] for c in result["candidates"]})
        self.assertNotIn("Dumbbell Row", {c["exercise"] for c in result["previously_performed"]})

    def test_dual_use_requires_explicit_logged_work(self):
        rows = [_row("2026-06-01", "Bodyweight Squat"),
                _row("2026-06-02", "Glute Bridge", set_role="working")]
        result = rotation_candidates(rows, _DB, _CATALOG, {}, _TODAY)
        old = {item["exercise"] for item in result["previously_performed"]}
        self.assertIn("Glute Bridge", old)
        self.assertNotIn("Bodyweight Squat", old)

    def test_prior_options_do_not_disappear_when_no_novel_options_exist(self):
        name = "Dumbbell Row"
        catalog = {name.lower(): _CATALOG[name.lower()]}
        result = rotation_candidates([_row("2026-07-01", name)], _DB, catalog, {}, _TODAY)
        self.assertEqual(result["candidates"], [])
        self.assertEqual([x["exercise"] for x in result["previously_performed"]], [name])


if __name__ == "__main__":
    unittest.main()
