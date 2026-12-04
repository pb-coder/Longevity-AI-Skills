"""Synthetic end-to-end weekly planning through the public command-line tools.

The drafts here represent coach-authored input; these tests do not exercise an
AI host or establish that a given prescription is good training.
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

ROOT = Path(__file__).resolve().parents[1]
READER = ROOT / 'workout-coach/scripts/read_tracker.py'
PUBLISHER = ROOT / 'workout-coach/scripts/publish_week.py'


class WeeklyJourneyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(ROOT / 'tests/fixtures/person_a', self.root / 'person_a')
        self.env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(self.root)}

    def run_cli(self, script, *args):
        return subprocess.run([sys.executable, str(script), *args], env=self.env,
                              text=True, capture_output=True)

    def snapshot(self, today, *args):
        result = self.run_cli(READER, '--person', 'person_a', '--today', today,
                              '--weekly', '--for-coach', *args)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def publish(self, snapshot, draft, source='--draft'):
        tracker_file = self.root / 'snapshot.json'
        draft_file = self.root / 'draft.json'
        tracker_file.write_text(json.dumps(snapshot))
        draft_file.write_text(json.dumps(draft))
        return self.run_cli(PUBLISHER, '--person', 'person_a', '--tracker', str(tracker_file),
                            source, str(draft_file))

    @staticmethod
    def draft(snapshot):
        week = snapshot['weekly_plan']
        names = ['Cable Lateral Raise', 'Flat Barbell Bench Press', 'Dumbbell Bicep Curl']
        return {'as_of': week['as_of'], 'week_start': week['week_start'],
                'week_end': week['week_end'],
                'exercise_review': {'reviewed_on': week['as_of'], 'outcome': 'kept',
                                    'reason': 'Initial selection reviewed.'}, 'sessions': [
                    {'id': f'session-{n}', 'date': day, 'type': 'Strength',
                     'duration_min': 45, 'gym': 'Gym A',
                     'exercises': [{'name': name, 'sets': [{'reps': 8}]} for name in names]}
                    for n, day in enumerate(week['training_days'], 1)]}

    def test_create_revisit_amend_and_next_week(self):
        snapshot = self.snapshot('2026-05-17', '--training-days', '2026-05-18,2026-05-22',
                                 '--minutes', '45')
        self.assertEqual(snapshot['weekly_plan']['observed_revision'], 0)
        self.assertFalse(snapshot.get('existing_week'))
        self.assertFalse(snapshot.get('prior_week'))
        draft = self.draft(snapshot)
        created = self.publish(snapshot, draft)
        self.assertEqual(created.returncode, 0, created.stderr)
        result = json.loads(created.stdout)
        self.assertEqual(result['revision'], 1)
        self.assertEqual(self.publish(snapshot, draft).returncode, 0)  # safe retry
        workout = Path(result['workout_md_path']).read_text()
        self.assertLess(workout.index('Cable Lateral Raise'), workout.index('Flat Barbell Bench Press'))
        self.assertLess(workout.index('Flat Barbell Bench Press'), workout.index('Dumbbell Bicep Curl'))

        revisit = self.snapshot('2026-05-20', '--training-days', '2026-05-22', '--minutes', '45')
        self.assertEqual(revisit['existing_week']['revision'], 1)
        self.assertEqual(revisit['weekly_plan']['session_count'], 2)
        retained = revisit['existing_week']['prescription']['sessions'][0]
        revised = copy.deepcopy(draft['sessions'][1])
        revised['exercises'][1]['name'] = 'Incline Barbell Bench Press'
        amended = self.publish(revisit, {'replacements': [revised]}, '--amend')
        self.assertEqual(amended.returncode, 0, amended.stderr)
        self.assertEqual(json.loads(amended.stdout)['revision'], 2)

        stale = copy.deepcopy(draft)
        stale['sessions'][1]['type'] = 'Changed'
        conflict = self.publish(snapshot, stale)
        self.assertEqual(conflict.returncode, 2)
        self.assertEqual(json.loads(conflict.stderr)['kind'], 'stale_snapshot')
        latest = self.snapshot('2026-05-20', '--training-days', '2026-05-22', '--minutes', '45')
        self.assertEqual(latest['existing_week']['prescription']['sessions'][0], retained)
        self.assertEqual(latest['existing_week']['prescription']['sessions'][1], revised)
        next_week = self.snapshot('2026-05-24', '--sessions', '2', '--minutes', '45')
        self.assertFalse(next_week.get('existing_week'))
        self.assertEqual(next_week['prior_week']['revision'], 2)
        self.assertEqual(next_week['prior_week']['prescription']['sessions'][1], revised)

    def test_profile_restrictions_and_date_and_duration_validation(self):
        profile = {'default_gym': 'Gym A', 'restrictions': [
            {'exercise': 'Flat Barbell Bench Press', 'type': 'unavailable', 'location': 'Gym A'}]}
        (self.root / 'person_a/data/coach_profile.json').write_text(json.dumps(profile))
        snapshot = self.snapshot('2026-05-17', '--training-days', '2026-05-18,2026-05-22',
                                 '--minutes', '45')
        draft = self.draft(snapshot)
        blocked = self.publish(snapshot, draft)
        self.assertEqual(blocked.returncode, 2)
        self.assertTrue(any('excluded exercise' in x for x in json.loads(blocked.stderr)['issues']))
        draft['sessions'][0]['gym'] = draft['sessions'][1]['gym'] = 'Gym B'
        too_long = copy.deepcopy(draft)
        too_long['sessions'][0]['duration_min'] = 46
        error = self.publish(snapshot, too_long)
        self.assertEqual(error.returncode, 2)
        self.assertTrue(any('duration' in x for x in json.loads(error.stderr)['issues']))
        wrong_day = copy.deepcopy(draft)
        wrong_day['sessions'][1]['date'] = '2026-05-21'
        error = self.publish(snapshot, wrong_day)
        self.assertEqual(error.returncode, 2)
        self.assertTrue(any('training days' in x for x in json.loads(error.stderr)['issues']))
        accepted = self.publish(snapshot, draft)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)

    def test_unknown_session_count_and_flexible_sessions(self):
        # This fixture has no saved session count, so the host must ask; the
        # snapshot cannot make that choice from the user's training history.
        unknown = self.snapshot('2026-05-17')
        self.assertIsNone(unknown['weekly_plan'].get('session_count'))
        snapshot = self.snapshot('2026-05-17', '--sessions', '2', '--minutes', '30')
        self.assertEqual(snapshot['weekly_plan']['training_days'], [])
        week = snapshot['weekly_plan']
        draft = {'as_of': week['as_of'], 'week_start': week['week_start'],
                 'week_end': week['week_end'],
                 'exercise_review': {'reviewed_on': week['as_of'], 'outcome': 'kept',
                                     'reason': 'Initial selection reviewed.'}, 'sessions': [
                     {'id': f'flex-{n}', 'type': 'Strength', 'duration_min': 30,
                      'exercises': [{'name': 'Bodyweight Split Squat', 'sets': [{'reps': 10}]}]}
                     for n in (1, 2)]}
        result = self.publish(snapshot, draft)
        self.assertEqual(result.returncode, 0, result.stderr)
        saved = json.loads(Path(json.loads(result.stdout)['prescription_path']).read_text())
        self.assertEqual([x.get('date') for x in saved['prescription']['sessions']], [None, None])


if __name__ == '__main__':
    unittest.main()
