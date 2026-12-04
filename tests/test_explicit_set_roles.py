"""Role-aware dual-use exercises without inventing intent for legacy rows."""
import copy
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from shared.monthly_csv import upsert_rows, read_monthly, upsert_monthly_strength_session
from shared.monthly_csv_schema import MONTHLY_HEADERS, supported_monthly_header
from workout_coach.lib.adherence import reconcile_plan, weekly_plan_for_history
from workout_coach.lib.blocks import block_from_plan, load_pattern_catalog, rotation_candidates
from workout_coach.lib.extract import extract_rows, load_exercises_db
from workout_coach.lib.progression import build_next_dose
from workout_coach.lib.strength import estimated_1rm, session_history, weekly_volume_per_muscle
from workout_coach.lib.sessions import _is_working_set, build_monthly_sessions, progression_summary
from workout_coach.lib.plan_validators import _direct_sets_by_muscle
from workout_coach.lib.weekly_prescription import render_week, validate_week

ROOT = Path(__file__).resolve().parents[1]
DB = load_exercises_db(ROOT / 'shared/exercises-database.md')
CATALOG = load_pattern_catalog(DB)
TODAY = date(2026, 5, 20)


class ExplicitSetRoleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        p = patch('shared.person_paths.WORKOUT_TRACKER_ROOT', Path(self.tmp.name))
        p.start()
        self.addCleanup(p.stop)
        self.doc = {'as_of': '2026-05-17', 'week_start': '2026-05-18',
                    'week_end': '2026-05-24', 'sessions': [
                        {'id': 'a', 'date': '2026-05-18', 'type': 'Lower',
                         'duration_min': 30, 'exercises': [
                             {'name': 'Bodyweight Squat', 'sets': [
                                 {'reps': 5, 'warmup': True},
                                 {'reps': 10, 'warmup': False}]}]}]}
        self.snapshot = {'weekly_plan': {'as_of': '2026-05-17',
                         'week_start': '2026-05-18', 'week_end': '2026-05-24',
                         'session_count': 1, 'session_target_min': 30}}

    def test_explicit_work_flows_from_storage_to_plan_adherence_and_progress(self):
        self.assertEqual(validate_week(self.doc, self.snapshot)[0], [])
        self.assertIn('5 (warmup) /// 10 (working)', render_week(self.doc))
        raw = [{'date': '2026-05-18', 'num': 1, 'exercise': 'Bodyweight Squat',
                'set': 1, 'reps': 5, 'kg': 0, 'set_role': 'warmup'},
               {'date': '2026-05-18', 'num': 1, 'exercise': 'Bodyweight Squat',
                'set': 2, 'reps': 10, 'kg': 0, 'set_role': 'working'},
               {'date': '2026-05-18', 'num': 2, 'exercise': 'Glute Bridge',
                'set': 1, 'reps': 12, 'kg': 0, 'set_role': 'working'}]
        self.assertEqual(upsert_rows('Person', '2026.05', raw)['added'], 3)
        loaded = read_monthly('Person', '2026.05')
        self.assertEqual([x['set_role'] for x in loaded if x['exercise'] != 'TOTAL'],
                         ['warmup', 'working', 'working'])
        rows, _, _ = extract_rows('Person', 6, TODAY)
        volume = weekly_volume_per_muscle(rows, DB, TODAY, 7, set())
        self.assertEqual(volume['current']['quads'], 1.0)
        self.assertEqual(volume['current']['glutes'], 1.5)
        history = session_history(rows, CATALOG)
        self.assertEqual(history['bodyweight squat'][0]['reps'], [10])
        result = build_next_dose(rows, CATALOG, [], None, {'policy': 'progress'}, TODAY)
        uncovered = {x['exercise'] for x in result['uncovered']['exercises']}
        self.assertIn('Bodyweight Squat', uncovered)

        record = {'schema_version': 1, 'revision': 1, 'prescription': self.doc}
        plan = weekly_plan_for_history(record, DB)
        self.assertEqual(plan['workouts'][0]['slots'][0]['prescribed_sets'], 1)
        rec = reconcile_plan(plan, date(2026, 5, 18), date(2026, 5, 25), rows, DB, CATALOG)
        squat = next(x for x in rec['per_exercise'] if x['name'] == 'Bodyweight Squat')
        self.assertEqual((squat['prescribed_sets'], squat['performed_sets']), (1, 1))
        block = block_from_plan(plan, CATALOG)
        self.assertIn('Bodyweight Squat', [s['exercise'] for slots in block['sessions'].values() for s in slots])

    def test_legacy_unknown_is_not_reclassified_and_old_v2_header_is_accepted(self):
        self.assertTrue(supported_monthly_header(MONTHLY_HEADERS[:21]))
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Bodyweight Squat',
               'set': 1, 'reps': 10, 'kg': 0}
        upsert_rows('Person', '2026.05', [row])
        rows, _, _ = extract_rows('Person', 6, TODAY)
        self.assertIsNone(rows[0]['set_role'])
        self.assertNotIn('quads', weekly_volume_per_muscle(rows, DB, TODAY, 7, set())['current'])
        self.assertNotIn('bodyweight squat', session_history(rows, CATALOG))
        doc = copy.deepcopy(self.doc)
        doc['sessions'][0]['exercises'][0]['sets'] = [{'reps': 10}]
        self.assertTrue(any('working set' in x for x in validate_week(doc, self.snapshot)[0]))
        record = {'schema_version': 1, 'revision': 1, 'prescription': doc}
        self.assertEqual(weekly_plan_for_history(record, DB)['workouts'][0]['slots'][0]['prescribed_sets'], 0)
        self.assertIn('10 (role unspecified)', render_week(doc))

    def test_role_labels_do_not_change_ordinary_exercise_rendering(self):
        doc = copy.deepcopy(self.doc)
        doc['sessions'][0]['exercises'][0] = {'name': 'Push-Up', 'sets': [{'reps': 10, 'warmup': False}]}
        self.assertIn('- Push-Up: 10\n', render_week(doc))

    def test_role_change_requires_explicit_correction(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 12, 'kg': 0}
        upsert_rows('Person', '2026.05', [row])
        changed = {**row, 'set_role': 'working'}
        self.assertEqual(upsert_rows('Person', '2026.05', [changed])['conflicts'], 1)
        self.assertEqual(upsert_rows('Person', '2026.05', [changed], replace_conflicts=True)['replaced'], 1)
        self.assertEqual(read_monthly('Person', '2026.05')[0]['set_role'], 'working')

    def test_role_correction_preserves_existing_session_metrics(self):
        for day, kg, initial_role in [('2026-05-18', 10, None), ('2026-05-19', 0, 'working')]:
            with self.subTest(kg=kg):
                row = {'date': day, 'num': 1, 'exercise': 'Glute Bridge', 'set': 1,
                       'reps': 10, 'kg': kg, 'set_role': initial_role, 'notes': 'Deload Workout'}
                upsert_rows('Person', '2026.05', [row])
                upsert_monthly_strength_session('Person', [{'date': day, 'duration_min': 30,
                                                            'avg_hr': 123, 'active_cal': 200}], today_d=TODAY)
                correction = {k: v for k, v in row.items() if k != 'notes'} | {'set_role': 'warmup'}
                self.assertEqual(upsert_rows('Person', '2026.05', [correction], replace_conflicts=True)['replaced'], 1)
                total = next(r for r in read_monthly('Person', '2026.05')
                             if r['date'] == day and r['exercise'] == 'TOTAL')
                self.assertEqual((total['duration'], total['avg_hr'], total['active_cal']), ('30:00', 123, 200))
                self.assertIn('Deload Workout', total['notes'])
                rows, totals, summaries = extract_rows('Person', 6, TODAY)
                session = next(x for x in build_monthly_sessions(rows, summaries, totals) if x['date'] == day)
                self.assertEqual((session['session_kind'], session['avg_hr']), ('other', 123))
                self.assertTrue(session['is_deload'])

    def test_sparse_role_corrections_validate_merged_notes_and_allow_clearing(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 12, 'kg': 0, 'notes': '(warmup)'}
        upsert_rows('Person', '2026.05', [row])
        change = {k: v for k, v in row.items() if k != 'notes'} | {'set_role': 'working'}
        before = read_monthly('Person', '2026.05')
        for dry_run in (True, False):
            result = upsert_rows('Person', '2026.05', [change], replace_conflicts=True, dry_run=dry_run)
            self.assertEqual(result['conflicts'], 1)
            self.assertEqual(read_monthly('Person', '2026.05'), before)
        clear = {**change, 'clear_notes': True}
        self.assertEqual(upsert_rows('Person', '2026.05', [clear], replace_conflicts=True)['replaced'], 1)
        self.assertIsNone(read_monthly('Person', '2026.05')[0]['notes'])
        inverse = {k: v for k, v in row.items() if k != 'set_role'}
        self.assertEqual(upsert_rows('Person', '2026.05', [inverse], replace_conflicts=True)['conflicts'], 1)
        self.assertEqual(read_monthly('Person', '2026.05')[0]['set_role'], 'working')

    def test_explicit_working_contextual_notes_are_preserved(self):
        for i, note in enumerate(('left knee felt better after the warm-up', 'not a warm-up'), 1):
            row = {'date': '2026-05-18', 'num': i, 'exercise': 'Glute Bridge',
                   'set': i, 'reps': 12, 'kg': 0, 'set_role': 'working', 'notes': note}
            self.assertEqual(upsert_rows('Person', '2026.05', [row])['added'], 1)
        rows, _, _ = extract_rows('Person', 6, TODAY)
        self.assertTrue(all(_is_working_set(row) for row in rows))
        self.assertEqual([row['notes'] for row in rows],
                         ['left knee felt better after the warm-up', 'not a warm-up'])

    def test_wellness_never_becomes_a_strength_rotation_candidate(self):
        self.assertTrue(CATALOG['yoga']['is_wellness'])
        self.assertTrue(load_pattern_catalog()['yoga']['is_wellness'])
        rows = [{'date': '2026-05-18', 'exercise': 'Yoga', 'reps': 10, 'kg': 0}]
        result = rotation_candidates(rows, DB, CATALOG, {}, TODAY)
        names = {x['exercise'] for x in result['candidates']}
        self.assertNotIn('Yoga', names)
        self.assertNotIn('Stretching', names)

    def test_blank_note_placeholder_does_not_clear_subjective_observation(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 12, 'kg': 0, 'notes': 'left knee felt unstable'}
        upsert_rows('Person', '2026.05', [row])
        changed = {**row, 'notes': '', 'set_role': 'working'}
        self.assertEqual(upsert_rows('Person', '2026.05', [changed], replace_conflicts=True)['replaced'], 1)
        saved = read_monthly('Person', '2026.05')[0]
        self.assertEqual(saved['notes'], 'left knee felt unstable')
        self.assertEqual(saved['set_role'], 'working')

    def test_public_logger_clears_a_note_only_with_explicit_correction(self):
        root = Path(self.tmp.name)
        payload_path = root / 'payload.json'
        env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(root)}
        logger = ROOT / 'workout-logger/scripts/append_workout.py'
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 12, 'kg': 0, 'notes': '(warmup)', 'set_role': 'warmup'}
        payload_path.write_text(json.dumps({'rows': [row]}))
        command = [sys.executable, str(logger), '--person', 'Person', str(payload_path)]
        self.assertEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
        row.update(set_role='working', notes='')
        payload_path.write_text(json.dumps({'rows': [row]}))
        replace = [sys.executable, str(logger), '--person', 'Person', '--replace-conflicts', str(payload_path)]
        conflict = subprocess.run(replace, env=env, capture_output=True, text=True)
        self.assertNotEqual(conflict.returncode, 0)
        self.assertEqual(read_monthly('Person', '2026.05')[0]['notes'], '(warmup)')
        row['clear_notes'] = True
        payload_path.write_text(json.dumps({'rows': [row]}))
        result = subprocess.run(replace, env=env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = read_monthly('Person', '2026.05')[0]
        self.assertIsNone(saved['notes'])
        self.assertEqual(saved['set_role'], 'working')

    def test_legacy_dual_use_rows_do_not_enter_working_analytics(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 10, 'kg': 10}
        upsert_rows('Person', '2026.05', [row])
        rows, _, _ = extract_rows('Person', 6, TODAY)
        self.assertFalse(_is_working_set(rows[0]))
        self.assertNotIn('Glute Bridge', estimated_1rm(rows, catalog=CATALOG))
        self.assertNotIn('glute bridge', session_history(rows, CATALOG))
        self.assertNotIn('glutes', weekly_volume_per_muscle(rows, DB, TODAY, 7, set())['current'])
        legacy = _direct_sets_by_muscle('## Workout 1: Legs\n- Glute Bridge: 8 /// 8\n')
        self.assertNotIn('glutes', legacy)

    def test_explicit_warmup_never_becomes_progression_reference(self):
        rows = [{'date': '2026-05-18', 'exercise': 'Glute Bridge', 'reps': 10,
                 'kg': 10, 'set_role': 'working'},
                {'date': '2026-05-18', 'exercise': 'Glute Bridge', 'reps': 5,
                 'kg': 12, 'set_role': 'warmup'}]
        summary = progression_summary(rows, CATALOG)
        self.assertEqual(len(summary), 1)
        self.assertIn('10kg x 10', summary[0]['last'])
        self.assertNotIn('12kg', summary[0]['last'])

    def test_empty_role_clears_only_with_explicit_correction(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 12, 'kg': 0, 'set_role': 'working'}
        upsert_rows('Person', '2026.05', [row])
        clear = {**row, 'set_role': ''}
        self.assertEqual(upsert_rows('Person', '2026.05', [clear])['skipped'], 1)
        self.assertEqual(read_monthly('Person', '2026.05')[0]['set_role'], 'working')
        self.assertEqual(upsert_rows('Person', '2026.05', [clear], replace_conflicts=True)['replaced'], 1)
        self.assertIsNone(read_monthly('Person', '2026.05')[0]['set_role'])

    def test_explicit_timed_bodyweight_work_has_total_for_device_import(self):
        row = {'date': '2026-05-18', 'num': 1, 'exercise': 'Glute Bridge',
               'set': 1, 'reps': 0, 'kg': 0, 'duration': '0:30', 'set_role': 'working'}
        upsert_rows('Person', '2026.05', [row])
        upsert_monthly_strength_session('Person', [{'date': row['date'], 'duration_min': 30,
                                                    'avg_hr': 123, 'active_cal': 200}], today_d=TODAY)
        total = next(r for r in read_monthly('Person', '2026.05') if r['exercise'] == 'TOTAL')
        self.assertEqual((total['duration'], total['avg_hr'], total['active_cal']), ('30:00', 123, 200))
        rows, totals, summaries = extract_rows('Person', 6, TODAY)
        self.assertTrue(_is_working_set(rows[0]))
        self.assertEqual(build_monthly_sessions(rows, summaries, totals)[0]['session_kind'], 'strength')

    def test_public_cli_weighted_timed_work_preserves_set_and_session_metrics(self):
        root = Path(self.tmp.name)
        (root / 'Person/data/monthly').mkdir(parents=True)
        env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(root)}
        reader = ROOT / 'workout-coach/scripts/read_tracker.py'
        publisher = ROOT / 'workout-coach/scripts/publish_week.py'
        logger = ROOT / 'workout-logger/scripts/append_workout.py'
        snapshot = subprocess.run([sys.executable, str(reader), '--person', 'Person',
                                   '--weekly', '--for-coach', '--training-days', '2026-05-18',
                                   '--minutes', '30', '--today', '2026-05-17'],
                                  env=env, text=True, capture_output=True)
        self.assertEqual(snapshot.returncode, 0, snapshot.stderr)
        snapshot_path = root / 'snapshot.json'
        snapshot_path.write_text(snapshot.stdout)
        draft = copy.deepcopy(self.doc)
        draft['exercise_review'] = {'reviewed_on': draft['as_of'], 'outcome': 'kept',
                                    'reason': 'Initial selection reviewed.'}
        draft['sessions'][0]['exercises'] = [{'name': 'Glute Bridge', 'sets': [
            {'seconds': 30, 'load_kg': 10, 'warmup': False}]}]
        draft_path = root / 'draft.json'
        draft_path.write_text(json.dumps(draft))
        published = subprocess.run([sys.executable, str(publisher), '--person', 'Person',
                                    '--tracker', str(snapshot_path), '--draft', str(draft_path)],
                                   env=env, text=True, capture_output=True)
        self.assertEqual(published.returncode, 0, published.stderr)
        # A future week has an intended movement but no log yet. Preserve
        # explicit working provenance and never manufacture a load reference.
        future = subprocess.run([sys.executable, str(reader), '--person', 'Person',
                                 '--weekly', '--for-coach', '--sessions', '1',
                                 '--today', '2026-05-24'], env=env, text=True, capture_output=True)
        self.assertEqual(future.returncode, 0, future.stderr)
        projected = json.loads(future.stdout)
        slot = next(s for s in projected['block']['slots'] if s['exercise'] == 'Glute Bridge')
        self.assertTrue(slot['explicit_work'])
        self.assertEqual(slot['pattern'], 'GLUTES/Compound')
        reference = next(e for e in projected['next_dose']['exercises'] if e['exercise'] == 'Glute Bridge')
        self.assertEqual(reference['action'], 'no_history')
        self.assertIsNone(reference.get('load_kg'))
        payload_path = root / 'payload.json'
        payload_path.write_text(json.dumps({'rows': [{'date': '2026-05-18', 'num': 1,
            'exercise': 'Glute Bridge', 'set': 1, 'reps': 0, 'kg': 10,
            'duration_min': '0:30', 'set_role': 'working'}]}))
        command = [sys.executable, str(logger), '--person', 'Person', str(payload_path)]
        written = subprocess.run(command, env=env, text=True, capture_output=True)
        self.assertEqual(written.returncode, 0, written.stderr)
        self.assertEqual(subprocess.run(command, env=env, capture_output=True).returncode, 0)
        upsert_monthly_strength_session('Person', [{'date': '2026-05-18', 'duration_min': 30,
                                                    'avg_hr': 123, 'active_cal': 200}], today_d=TODAY)
        stored = read_monthly('Person', '2026.05')
        row = next(r for r in stored if r['exercise'] == 'Glute Bridge')
        total = next(r for r in stored if r['exercise'] == 'TOTAL')
        self.assertEqual((row['duration'], row['set_role']), ('0:30', 'working'))
        self.assertEqual((total['duration'], total['avg_hr']), ('30:00', 123))
        rows, totals, summaries = extract_rows('Person', 6, TODAY)
        self.assertEqual(rows[0]['duration_min'], 0.5)
        session = build_monthly_sessions(rows, summaries, totals)[0]
        self.assertEqual((session['session_kind'], session['avg_hr']), ('strength', 123))
        record = json.loads(Path(json.loads(published.stdout)['prescription_path']).read_text())
        plan = weekly_plan_for_history(record, DB)
        rec = reconcile_plan(plan, date(2026, 5, 18), date(2026, 5, 25), rows, DB, CATALOG)
        self.assertEqual((rec['sets_prescribed'], rec['sets_performed']), (1, 1))

    def test_public_logger_preserves_v2_unknown_and_rejects_conflicting_intent(self):
        root = Path(self.tmp.name)
        folder = root / 'Person/data/monthly'
        folder.mkdir(parents=True)
        path = folder / '2026.05.csv'
        old = [''] * 21
        old[1:7] = ['2026-05-18', '1', 'Bodyweight Squat', '1', '10', '0']
        with path.open('w', newline='') as f:
            writer = csv.writer(f)
            writer.writerow(MONTHLY_HEADERS[:21])
            writer.writerow(old)
        payload = {'rows': [{'date': '2026-05-19', 'num': 1, 'exercise': 'Bodyweight Squat',
                             'set': 1, 'reps': 12, 'kg': 0, 'set_role': 'working'}]}
        payload_path = root / 'payload.json'
        payload_path.write_text(json.dumps(payload))
        logger = ROOT / 'workout-logger/scripts/append_workout.py'
        env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(root)}
        result = subprocess.run([sys.executable, str(logger), '--person', 'Person', str(payload_path)],
                                env=env, text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        rows = [r for r in read_monthly('Person', '2026.05') if r['exercise'] != 'TOTAL']
        self.assertEqual([r['set_role'] for r in rows], [None, 'working'])
        self.assertEqual(path.read_text().splitlines()[0].split(','), MONTHLY_HEADERS)
        reader = ROOT / 'workout-coach/scripts/read_tracker.py'
        snapshot = subprocess.run([sys.executable, str(reader), '--person', 'Person',
                                   '--weekly', '--for-coach', '--sessions', '1',
                                   '--today', '2026-05-20', '--months', '6'],
                                  env=env, text=True, capture_output=True)
        self.assertEqual(snapshot.returncode, 0, snapshot.stderr)
        projected = json.loads(snapshot.stdout)
        session = next(x for x in projected['monthly_sessions'] if x['date'] == '2026-05-19')
        self.assertEqual(session['session_kind'], 'strength')
        replay = subprocess.run([sys.executable, str(logger), '--person', 'Person', str(payload_path)],
                                env=env, text=True, capture_output=True)
        self.assertEqual(replay.returncode, 0, replay.stderr)
        self.assertEqual(len([r for r in read_monthly('Person', '2026.05') if r['exercise'] != 'TOTAL']), 2)
        payload['rows'][0].update(date='2026-05-20', notes='warm-up', set_role='working')
        payload_path.write_text(json.dumps(payload))
        rejected = subprocess.run([sys.executable, str(logger), '--person', 'Person', str(payload_path)],
                                  env=env, text=True, capture_output=True)
        self.assertNotEqual(rejected.returncode, 0)
        self.assertIn('conflicts with warmup note', rejected.stderr)


if __name__ == '__main__':
    unittest.main()
