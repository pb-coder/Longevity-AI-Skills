"""Exercise the published-plan -> actual log -> next-review contract."""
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
LOGGER = ROOT / 'workout-logger/scripts/append_workout.py'


class WeeklyLogFeedbackTests(unittest.TestCase):
    def test_published_work_and_logged_substitution_reach_next_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / 'tests/fixtures/person_a', root / 'person_a')
            env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(root)}

            def run(script, *args):
                result = subprocess.run([sys.executable, str(script), *args], env=env,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            def read(today, *args):
                return json.loads(run(READER, '--person', 'person_a', '--today', today,
                                      '--weekly', '--for-coach', *args))

            snapshot = read('2026-05-24', '--training-days', '2026-05-25,2026-05-29')
            week = snapshot['weekly_plan']
            doc = {'as_of': week['as_of'], 'week_start': week['week_start'],
                   'week_end': week['week_end'],
                   'exercise_review': {'reviewed_on': week['as_of'], 'outcome': 'kept',
                                       'reason': 'Initial selection reviewed.'}, 'sessions': [
                       {'id': 'a', 'date': '2026-05-25', 'type': 'Full Body', 'duration_min': 45,
                        'exercises': [
                            {'name': 'Flat Barbell Bench Press', 'sets': [{'reps': 8, 'load_kg': 40}]},
                            {'name': 'Barbell Back Squat', 'sets': [{'reps': 8, 'load_kg': 50}]},
                        ]},
                       {'id': 'b', 'date': '2026-05-29', 'type': 'Full Body', 'duration_min': 45,
                        'exercises': [{'name': 'Dumbbell Row', 'sets': [{'reps': 8, 'load_kg': 20}]}]},
                   ]}
            snapshot_path, draft_path = root / 'snapshot.json', root / 'draft.json'
            snapshot_path.write_text(json.dumps(snapshot))
            draft_path.write_text(json.dumps(doc))
            run(PUBLISHER, '--person', 'person_a', '--tracker', str(snapshot_path),
                '--draft', str(draft_path))

            rows = [
                {'date': '2026-05-25', 'num': 1, 'exercise': 'Incline Barbell Bench Press',
                 'set': 1, 'reps': 8, 'kg': 40},
                {'date': '2026-05-25', 'num': 2, 'exercise': 'Barbell Back Squat',
                 'set': 1, 'reps': 8, 'kg': 50},
            ]
            log_path = root / 'log.json'
            log_path.write_text(json.dumps({'rows': rows}))
            run(LOGGER, '--person', 'person_a', str(log_path))

            result = read('2026-05-31', '--sessions', '2')
            self.assertEqual(result['prior_week']['prescription'], doc)
            self.assertEqual({slot['exercise'] for slot in result['block']['slots']},
                             {'Flat Barbell Bench Press', 'Barbell Back Squat', 'Dumbbell Row'})
            self.assertEqual(result['adherence']['sessions_matched_to_logs'], 1)
            self.assertEqual(result['adherence']['logged_sets_for_planned_exercises'], 1)
            self.assertEqual(result['adherence']['sets_off_plan'], 1)
            self.assertIn({'prescribed': 'Flat Barbell Bench Press',
                           'performed': 'Incline Barbell Bench Press',
                           'muscle': 'chest', 'date': '2026-05-25'},
                          result['adherence']['possible_substitutions'])
            self.assertTrue(any(x.get('planned') == 'Flat Barbell Bench Press'
                                and x.get('performed') == 'Incline Barbell Bench Press'
                                for x in result['block']['possible_exercise_substitutions']))
            self.assertFalse(any(x.get('exercise') == 'Flat Barbell Bench Press'
                                 and x.get('swapped')
                                 for x in result['exercise_fit'].get('history', [])))
            self.assertEqual(result['observation_coverage']['unrecorded_training'], 'unknown')
            self.assertEqual(result['adherence']['workout_indices_without_log_match'], [2])
            self.assertNotIn('workouts_never_done', result['adherence'])
            self.assertNotIn('missed_sessions', result['adherence'])
            self.assertIn('not proof of a missed workout', result['adherence']['interpretation'])

    def test_explicit_dual_use_work_survives_publish_log_and_review(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'Person/data/monthly').mkdir(parents=True)
            env = {**os.environ, 'WORKOUT_TRACKER_ROOT': str(root)}

            def run(script, *args):
                result = subprocess.run([sys.executable, str(script), *args], env=env,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stderr)
                return result.stdout

            def read(today, *args):
                return json.loads(run(READER, '--person', 'Person', '--today', today,
                                      '--weekly', '--for-coach', *args))

            snapshot = read('2026-05-17', '--training-days', '2026-05-18', '--minutes', '30')
            week = snapshot['weekly_plan']
            doc = {'as_of': week['as_of'], 'week_start': week['week_start'],
                   'week_end': week['week_end'],
                   'exercise_review': {'reviewed_on': week['as_of'], 'outcome': 'kept',
                                       'reason': 'Initial selection reviewed.'}, 'sessions': [
                       {'id': 'a', 'date': '2026-05-18', 'type': 'Lower', 'duration_min': 30,
                        'exercises': [{'name': 'Bodyweight Squat', 'sets': [
                            {'reps': 5, 'warmup': True}, {'reps': 10, 'warmup': False}]}]}]}
            tracker, draft, payload = root / 'snapshot.json', root / 'draft.json', root / 'log.json'
            tracker.write_text(json.dumps(snapshot))
            draft.write_text(json.dumps(doc))
            run(PUBLISHER, '--person', 'Person', '--tracker', str(tracker), '--draft', str(draft))
            payload.write_text(json.dumps({'rows': [
                {'date': '2026-05-18', 'num': 1, 'exercise': 'Bodyweight Squat',
                 'set': 1, 'reps': 5, 'kg': 0, 'set_role': 'warmup'},
                {'date': '2026-05-18', 'num': 1, 'exercise': 'Bodyweight Squat',
                 'set': 2, 'reps': 10, 'kg': 0, 'set_role': 'working'},
            ]}))
            run(LOGGER, '--person', 'Person', str(payload))
            review = read('2026-05-24', '--sessions', '1')
            self.assertEqual(review['prior_week']['prescription'], doc)
            self.assertEqual(review['adherence']['sessions_matched_to_logs'], 1)
            self.assertEqual(review['adherence']['sets_prescribed'], 1)
            self.assertEqual(review['adherence']['logged_sets_for_planned_exercises'], 1)
            self.assertTrue(any(x.get('exercise') == 'Bodyweight Squat'
                                for x in review['block']['slots']))
            self.assertEqual(next(x for x in review['monthly_sessions']
                                  if x['date'] == '2026-05-18')['session_kind'], 'strength')


if __name__ == '__main__':
    unittest.main()
