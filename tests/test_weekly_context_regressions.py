"""Regressions for authoritative weekly context and distinct block sessions."""
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from workout_coach.lib.adherence import weekly_plan_for_history
from workout_coach.lib.blocks import block_from_plan, derived_starting_load, load_pattern_catalog
from workout_coach.lib.coach_context import coach_context
from workout_coach.lib.extract import load_exercises_db

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / 'workout-coach/scripts/read_tracker.py'
PUBLISHER = ROOT / 'workout-coach/scripts/publish_week.py'


class WeeklyContextRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / 'tests/fixtures/person_a', self.root / 'person_a')
        self.env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(self.root)}

    def cli(self, script, *args):
        result = subprocess.run([sys.executable, str(script), *args], env=self.env,
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def read(self, today, *args):
        return self.cli(READER, '--person', 'person_a', '--today', today,
                        '--weekly', '--for-coach', *args)

    def publish(self, snapshot, draft):
        tracker_file, draft_file = self.root / 'snapshot.json', self.root / 'draft.json'
        tracker_file.write_text(json.dumps(snapshot))
        draft_file.write_text(json.dumps(draft))
        return self.cli(PUBLISHER, '--person', 'person_a', '--tracker', str(tracker_file),
                        '--draft', str(draft_file))

    def publish_first_week(self):
        snapshot = self.read('2026-05-17', '--training-days', '2026-05-18,2026-05-22')
        w = snapshot['weekly_plan']
        doc = {'as_of': w['as_of'], 'week_start': w['week_start'], 'week_end': w['week_end'],
               'exercise_review': {'reviewed_on': w['as_of'], 'outcome': 'kept',
                                   'reason': 'Initial selection reviewed.'},
               'sessions': [
                   {'id': 'first', 'date': '2026-05-18', 'type': 'Full Body', 'duration_min': 45,
                    'exercises': [{'name': 'Flat Barbell Bench Press', 'load_basis': None,
                                   'sets': [{'reps': 8}]}]},
                   {'id': 'second', 'date': '2026-05-22', 'type': 'Full Body', 'duration_min': 45,
                    'exercises': [{'name': 'Barbell Back Squat', 'sets': [{'reps': 8}]}]},
               ]}
        return doc, self.publish(snapshot, doc)

    def test_weekly_context_removes_legacy_rules_without_mutation(self):
        source = {'weekly_plan': {}, 'block': {'core_spec': {'directive': 'DO NOT COPY'},
                  'persist_with': '--from-plan', 'deload_prescribed': True,
                  'deload_reason': 'no_deload_on_record', 'deload_source': 'cadence',
                  'weeks_since_deload': 8, 'slots': [], 'sessions': {'day': [{'exercise': 'Example'}]}}}
        projected = coach_context(source)
        self.assertNotIn('core_spec', projected['block'])
        self.assertNotIn('persist_with', projected['block'])
        self.assertNotIn('deload_prescribed', projected['block'])
        self.assertNotIn('deload_reason', projected['block'])
        self.assertNotIn('deload_source', projected['block'])
        self.assertEqual(projected['block']['weeks_since_deload'], 8)
        self.assertIn('sessions', projected['block'])
        self.assertIn('core_spec', source['block'])
        self.assertIn('persist_with', source['block'])
        self.assertTrue(source['block']['deload_prescribed'])

    def test_incomplete_logs_are_not_called_confirmed_misses(self):
        raw = {'weekly_plan': {}, 'adherence': {
            'sessions_planned': 2, 'sessions_performed': 1, 'workouts_never_done': [2],
            'missed_sessions': [{'session': 'b', 'planned': 2, 'missed': 1}],
            'sets_performed': 3, 'completion_rate': 0.3,
            'benched': [{'exercise': 'Example', 'tested_count': 2, 'disposition': 'unasked',
                         'reason': 'performed in none of them', 'blocked_reason': 'fixed route floor'}],
            'bench_prompt': {'exercise': 'Example', 'question': 'What stops it?',
                             'n_awaiting_answer': 1},
            'per_exercise': [{'name': 'Example', 'performed_sets': 3,
                              'sessions_missed': 1, 'consecutive_unperformed': 2}],
            'substitutions': [{'prescribed': 'Example', 'performed': 'Alternative'}],
        }, 'block': {'slots': [{'exercise': 'Example', 'performed_instead': 'Alternative'}],
                     'pending_reconciliation': [{'planned': 'Example', 'performed': 'Alternative'}]}}
        before = copy.deepcopy(raw)
        view = coach_context(raw)
        observed = view['adherence']
        self.assertEqual(observed['sessions_matched_to_logs'], 1)
        self.assertEqual(observed['workout_indices_without_log_match'], [2])
        self.assertEqual(observed['sessions_without_log_match'][0]['unmatched'], 1)
        self.assertEqual(observed['logged_sets_for_planned_exercises'], 3)
        self.assertEqual(observed['logged_set_match_rate'], 0.3)
        self.assertEqual(observed['per_exercise'][0]['logged_sets_for_exercise'], 3)
        self.assertEqual(observed['possible_substitutions'], raw['adherence']['substitutions'])
        self.assertNotIn('reason', observed['exercise_review_candidates'][0])
        self.assertNotIn('blocked_reason', observed['exercise_review_candidates'][0])
        self.assertNotIn('question', observed['exercise_review_prompt'])
        self.assertIn('not proof of a missed workout', observed['interpretation'])
        self.assertEqual(view['block']['slots'][0]['possibly_performed_instead'], 'Alternative')
        self.assertIn('possible_exercise_substitutions', view['block'])
        self.assertEqual(raw, before)

    def test_same_title_weekly_sessions_remain_distinct_and_keep_type(self):
        record = {'schema_version': 1, 'revision': 1, 'prescription': {
            'as_of': '2026-05-17', 'week_start': '2026-05-18', 'week_end': '2026-05-24',
            'sessions': [
                {'id': 'a', 'type': 'Full Body', 'exercises': [
                    {'name': 'Flat Barbell Bench Press', 'sets': [{'reps': 8}]}]},
                {'id': 'b', 'type': 'Full Body', 'exercises': [
                    {'name': 'Barbell Back Squat', 'sets': [{'reps': 8}]}]},
            ]}}
        plan = weekly_plan_for_history(record)
        block = block_from_plan(plan, load_pattern_catalog())
        self.assertEqual(set(block['sessions']), {'full_body#a', 'full_body#b'})
        self.assertEqual(block['sessions']['full_body#a'][0]['exercise'], 'Flat Barbell Bench Press')
        self.assertEqual(block['sessions']['full_body#b'][0]['exercise'], 'Barbell Back Squat')
        self.assertEqual(set(block['session_types']), set(block['sessions']))

    def test_null_values_survive_both_envelopes_and_full_draft_revision(self):
        doc, _ = self.publish_first_week()
        snapshot = self.read('2026-05-20', '--training-days', '2026-05-22')
        existing = snapshot['existing_week']
        self.assertIsNone(existing['prescription']['sessions'][0]['exercises'][0]['load_basis'])
        canonical = json.dumps(existing['prescription'], sort_keys=True, ensure_ascii=False,
                               separators=(',', ':'), allow_nan=False)
        self.assertEqual(existing['digest'], hashlib.sha256(canonical.encode()).hexdigest()[:16])
        revised = copy.deepcopy(existing['prescription'])
        revised['as_of'] = snapshot['weekly_plan']['as_of']
        revised['sessions'][1]['exercises'][0]['sets'][0]['reps'] = 9
        result = self.publish(snapshot, revised)
        self.assertEqual(result['revision'], 2)
        later = self.read('2026-05-24', '--sessions', '2')
        prior = later['prior_week']
        self.assertEqual(prior['prescription']['sessions'][0], doc['sessions'][0])
        # A block is a whole prescription, not the last date fragment used
        # by adherence to prevent double counting across revisions.
        self.assertEqual({slot['exercise'] for slot in later['block']['slots']},
                         {'Flat Barbell Bench Press', 'Barbell Back Squat'})
        canonical = json.dumps(prior['prescription'], sort_keys=True, ensure_ascii=False,
                               separators=(',', ':'), allow_nan=False)
        self.assertEqual(prior['digest'], hashlib.sha256(canonical.encode()).hexdigest()[:16])

    def test_multiple_equipment_classes_do_not_derive_a_load(self):
        db = load_exercises_db(ROOT / 'shared/exercises-database.md')
        catalog = load_pattern_catalog(db)
        self.assertEqual(catalog['seal row']['equipment'], 'BB/DB')
        result = derived_starting_load('Seal Row', {'Seal Row': {
            'current_e1rm_kg': 80, 'last_date': '2026-05-17'}}, catalog, db)
        self.assertEqual(result['load_basis'], 'unknown_transfer')
        self.assertIsNone(result['load_kg'])

    def test_selected_week_corruption_is_visible_with_older_fallback(self):
        _, first = self.publish_first_week()
        snapshot = self.read('2026-05-19')
        revised = copy.deepcopy(snapshot['existing_week']['prescription'])
        revised['as_of'] = snapshot['weekly_plan']['as_of']
        revised['sessions'][1]['exercises'][0]['sets'][0]['reps'] = 9
        second = self.publish(snapshot, revised)
        path = Path(second['prescription_path'])
        damaged = json.loads(path.read_text())
        damaged['digest'] = '0' * 16
        path.write_text(json.dumps(damaged))
        selected = self.read('2026-05-20')
        self.assertEqual(selected['existing_week']['revision'], 1)
        self.assertTrue(selected['weekly_plan']['history_issues'])
        self.assertTrue(Path(first['prescription_path']).is_file())

    def test_future_revision_fork_does_not_hide_historical_block_sessions(self):
        self.publish_first_week()
        snapshot = self.read('2026-05-20', '--training-days', '2026-05-22')
        revised = copy.deepcopy(snapshot['existing_week']['prescription'])
        revised['as_of'] = '2026-05-20'
        revised['sessions'][1]['exercises'][0]['sets'][0]['reps'] = 9
        second = self.publish(snapshot, revised)
        future = json.loads(Path(second['prescription_path']).read_text())
        future['prescription']['as_of'] = '2026-05-22'
        future['prescription']['sessions'][1]['exercises'][0]['sets'][0]['reps'] = 11
        encoded = json.dumps(future['prescription'], sort_keys=True, ensure_ascii=False,
                             separators=(',', ':'), allow_nan=False)
        future['digest'] = hashlib.sha256(encoded.encode()).hexdigest()[:16]
        path = Path(second['prescription_path']).parent / f"2026-05-18-r0002-{future['digest']}.json"
        path.write_text(json.dumps(future))

        historical = self.read('2026-05-21', '--week-start', '2026-05-25', '--sessions', '2')
        self.assertEqual(historical['prior_week']['revision'], 2)
        self.assertEqual(historical['prior_week']['prescription']['sessions'][1]['exercises'][0]['sets'][0]['reps'], 9)
        self.assertEqual({slot['exercise'] for slot in historical['block']['slots']},
                         {'Flat Barbell Bench Press', 'Barbell Back Squat'})

    def test_selected_week_conflict_is_reported_only_after_its_as_of(self):
        _, first = self.publish_first_week()
        path = Path(first['prescription_path'])
        fork = json.loads(path.read_text())
        fork['prescription']['as_of'] = '2026-05-20'
        fork['prescription']['sessions'][1]['exercises'][0]['sets'][0]['reps'] = 9
        canonical = json.dumps(fork['prescription'], sort_keys=True, ensure_ascii=False,
                               separators=(',', ':'), allow_nan=False)
        fork['digest'] = hashlib.sha256(canonical.encode()).hexdigest()[:16]
        other = path.with_name(f"2026-05-18-r0001-{fork['digest']}.json")
        other.write_text(json.dumps(fork))

        before = self.read('2026-05-19', '--week-start', '2026-05-18')
        self.assertEqual(before['existing_week']['revision'], 1)
        self.assertFalse(before['weekly_plan'].get('history_issues'))
        after = self.read('2026-05-20', '--week-start', '2026-05-18')
        self.assertFalse(after.get('existing_week'))
        self.assertTrue(after['weekly_plan']['history_issues'])


if __name__ == '__main__':
    unittest.main()
