"""Regressions for merge-review findings across historical and current plans."""
import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from shared.monthly_csv import upsert_rows, read_monthly, upsert_monthly_strength_session
from shared.exercises_database import DATABASE_PATH
from workout_coach.lib.blocks import load_pattern_catalog
from workout_coach.lib.extract import extract_rows, load_exercises_db
from workout_coach.lib.sessions import build_monthly_sessions, progression_summary
from workout_coach.lib.strength import estimated_1rm
from workout_coach.lib.weekly_prescription import PublishError, _prescription_digest, publish_week


class MergeCompatibilityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        patcher = patch('shared.person_paths.WORKOUT_TRACKER_ROOT', self.root)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_existing_legacy_wellness_session_remains_immutable_on_amendment(self):
        # Construct a record accepted by the main-branch writer: before the
        # current category policy was added, stretching was a canonical item.
        past = {'id': 'mon', 'date': '2026-11-23', 'type': 'Strength', 'duration_min': 30,
                'exercises': [{'name': 'Push-Up', 'sets': [{'reps': 8}]},
                              {'name': 'Stretching', 'sets': [{'seconds': 30, 'warmup': True}]}]}
        future = {'id': 'fri', 'date': '2026-11-27', 'type': 'Strength', 'duration_min': 30,
                  'exercises': [{'name': 'Push-Up', 'sets': [{'reps': 8}]}]}
        doc = {'as_of': '2026-11-22', 'week_start': '2026-11-23',
               'week_end': '2026-11-29', 'sessions': [past, future]}
        digest = _prescription_digest(doc)
        folder = self.root / 'plans/Person/weekly'
        folder.mkdir(parents=True)
        path = folder / f'2026-11-23-r0001-{digest}.json'
        path.write_text(json.dumps({'schema_version': 1, 'revision': 1, 'digest': digest,
                                    'prescription': doc}))
        tracker = {'weekly_plan': {'person': 'Person', 'as_of': '2026-11-25',
                   'week_start': '2026-11-23', 'week_end': '2026-11-29',
                   'session_count': 2, 'session_target_min': 30, 'observed_revision': 1},
                   'existing_week': {'revision': 1, 'prescription': doc}}
        replacement = copy.deepcopy(future)
        replacement['exercises'][0]['sets'][0]['reps'] = 9
        result = publish_week('Person', {'replacements': [replacement]}, tracker, amend=True)
        self.assertEqual(json.loads(Path(result['prescription_path']).read_text())['prescription']['sessions'][0], past)
        # The exemption does not permit altering the protected history.
        tracker['weekly_plan']['observed_revision'] = 2
        tracker['existing_week']['revision'] = 2
        edited = copy.deepcopy(past)
        edited['exercises'][0]['sets'][0]['reps'] = 20
        with self.assertRaises(PublishError) as err:
            publish_week('Person', {'replacements': [edited]}, tracker, amend=True)
        self.assertEqual(err.exception.kind, 'history_conflict')
        # A newly invented historical slot is not grandfathered by category.
        new_past = copy.deepcopy(past)
        new_past['id'] = 'invented'
        tracker['weekly_plan']['session_count'] = 3
        complete = {'as_of': '2026-11-25', 'week_start': '2026-11-23',
                    'week_end': '2026-11-29', 'sessions': [past, new_past, replacement]}
        new_past['date'] = '2026-11-24'
        with self.assertRaises(PublishError) as err:
            publish_week('Person', complete, tracker)
        self.assertEqual(err.exception.kind, 'history_conflict')

    def test_explicit_working_bodyweight_and_timed_sessions_keep_imported_metrics(self):
        exercises = [('Push-Up', 12, 0, None), ('Plank', 0, 0, '0:30'),
                     ('Suitcase Carry', 0, 10, '0:30'), ('Bodyweight Squat', 12, 0, None)]
        for n, (name, reps, kg, duration) in enumerate(exercises, 1):
            day = f'2026-05-{n:02d}'
            upsert_rows('Person', '2026.05', [{'date': day, 'num': 1, 'exercise': name,
                                               'set': 1, 'reps': reps, 'kg': kg,
                                               'duration': duration, 'set_role': 'working'}])
            upsert_monthly_strength_session('Person', [{'date': day, 'duration_min': 30,
                                                       'avg_hr': 123}], today_d=date(2026, 5, 20))
        records = read_monthly('Person', '2026.05')
        totals = {r['date']: r for r in records if r['exercise'] == 'TOTAL'}
        self.assertEqual(len(totals), 4)
        self.assertTrue(all(r['avg_hr'] == 123 for r in totals.values()))
        rows, volumes, summaries = extract_rows('Person', 6, date(2026, 5, 20))
        sessions = build_monthly_sessions(rows, summaries, volumes)
        self.assertEqual([(s['session_kind'], s['avg_hr']) for s in sessions], [('strength', 123)] * 4)
        # Explicit work cannot transform catalogued cardio/wellness into strength.
        from shared.monthly_csv_values import _classify_session_rows
        for name in ('Yoga', 'Stretching', 'Outdoor Run'):
            for kg, reps in ((0, 0), (10, 10)):
                self.assertFalse(_classify_session_rows([{'exercise': name, 'set_role': 'working',
                                                           'reps': reps, 'kg': kg,
                                                           'duration': '0:30'}])[1])

    def test_seal_row_strength_trends_require_same_known_setup(self):
        db = load_exercises_db(DATABASE_PATH)
        catalog = load_pattern_catalog(db)
        rows = [{'exercise': 'Seal Row', 'date': f'2026-05-{day:02d}', 'kg': kg,
                 'reps': 10, 'notes': None} for day, kg in ((1, 20), (8, 40), (15, 60))]
        e1rm = estimated_1rm(rows, catalog=catalog)['Seal Row']
        self.assertIsNone(e1rm['prev_e1rm_kg'])
        self.assertIsNone(e1rm['delta_vs_prev_kg'])
        self.assertIsNone(e1rm['slope_kg_per_4w'])
        summary = progression_summary(rows, catalog)
        self.assertIsNone(summary[0]['prev'])
        self.assertIn('60kg', summary[0]['last'])
        same = [{**r, 'gym': 'A', 'machine': 'barbell'} for r in rows]
        self.assertIsNotNone(estimated_1rm(same, catalog=catalog)['Seal Row']['delta_vs_prev_kg'])
        self.assertIsNotNone(progression_summary(same, catalog)[0]['prev'])
        switched = [same[0], same[1], {**same[2], 'machine': 'dumbbell pair'}]
        self.assertIsNone(estimated_1rm(switched, catalog=catalog)['Seal Row']['delta_vs_prev_kg'])
        self.assertIsNone(progression_summary(switched, catalog)[0]['prev'])
        # A label without the gym, or a nonspecific dumbbell label, is not a
        # sufficient setup identity for paired-load comparisons.
        for context in ({'machine': 'barbell'}, {'gym': 'A', 'machine': 'dumbbell'}):
            ambiguous = [{**r, **context} for r in rows]
            self.assertIsNone(estimated_1rm(ambiguous, catalog=catalog)['Seal Row']['delta_vs_prev_kg'])
            self.assertIsNone(progression_summary(ambiguous, catalog)[0]['prev'])


if __name__ == '__main__':
    unittest.main()
