"""Automatic exercise-selection review scheduling and publication."""
import copy
import json
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

from workout_coach.lib.exercise_review import review_status
from workout_coach.lib.coach_context import coach_context
from workout_coach.lib.weekly_prescription import (
    PublishError, _prescription_digest, latest_published_weeks, publish_week,
    read_week_revisions,
)


class ExerciseReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mock = patch('shared.person_paths.WORKOUT_TRACKER_ROOT', Path(tmp.name))
        mock.start()
        self.addCleanup(mock.stop)
        self.root = Path(tmp.name)

    def snapshot(self, person, as_of, start, *, existing=None):
        day = date.fromisoformat(as_of)
        records = latest_published_weeks(person, day)
        prompt = review_status(day, start, records, existing_week=existing)
        return {'weekly_plan': {'person': person, 'week_start': start,
                'week_end': (date.fromisoformat(start) + timedelta(days=6)).isoformat(),
                'as_of': as_of, 'session_count': 1, 'session_target_min': 60,
                'observed_revision': existing['revision'] if existing else 0,
                'exercise_review': prompt}, **({'existing_week': existing} if existing else {})}

    @staticmethod
    def draft(snapshot, name='Dumbbell Bicep Curl', review=None):
        w = snapshot['weekly_plan']
        doc = {'as_of': w['as_of'], 'week_start': w['week_start'], 'week_end': w['week_end'],
               'sessions': [{'id': 'a', 'type': 'Strength', 'duration_min': 45,
                             'exercises': [{'name': name, 'sets': [{'reps': 8}]}]}]}
        if review:
            doc['exercise_review'] = {'reviewed_on': w['as_of'], 'outcome': review,
                                      'reason': 'Reviewed exercise fit and variety.'}
        return doc

    def test_initial_review_required_and_independent_for_two_people(self):
        one = self.snapshot('PersonA', '2026-01-04', '2026-01-05')
        self.assertEqual(one['weekly_plan']['exercise_review']['state'], 'initial')
        self.assertTrue(one['weekly_plan']['exercise_review']['required'])
        with self.assertRaisesRegex(PublishError, 'exercise_review'):
            publish_week('PersonA', self.draft(one), one)
        result = publish_week('PersonA', self.draft(one, review='kept'), one)
        record = json.loads(Path(result['prescription_path']).read_text())
        self.assertEqual(record['prescription']['exercise_review']['outcome'], 'kept')
        other = self.snapshot('PersonB', '2026-01-11', '2026-01-12')
        self.assertEqual(other['weekly_plan']['exercise_review']['state'], 'initial')

    def test_completed_and_deferred_review_clock(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        publish_week('Person', self.draft(first, review='kept'), first)
        early = self.snapshot('Person', '2026-02-14', '2026-02-16')
        self.assertEqual(early['weekly_plan']['exercise_review']['state'], 'not_due')
        due = self.snapshot('Person', '2026-02-15', '2026-02-16')
        self.assertEqual(due['weekly_plan']['exercise_review']['state'], 'due')
        self.assertTrue(due['weekly_plan']['exercise_review']['required'])
        publish_week('Person', self.draft(due, review='deferred'), due)
        again = self.snapshot('Person', '2026-02-22', '2026-02-23')
        self.assertEqual(again['weekly_plan']['exercise_review']['state'], 'due')
        publish_week('Person', self.draft(again, review='kept'), again)
        later = self.snapshot('Person', '2026-03-01', '2026-03-02')
        self.assertEqual(later['weekly_plan']['exercise_review']['state'], 'not_due')
        self.assertEqual(later['weekly_plan']['exercise_review']['last_reviewed_on'], '2026-02-22')

    def test_changed_and_kept_claims_match_prescribed_exercises(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        publish_week('Person', self.draft(first, review='kept'), first)
        due = self.snapshot('Person', '2026-02-15', '2026-02-16')
        with self.assertRaisesRegex(PublishError, 'no working exercise'):
            publish_week('Person', self.draft(due, review='changed'), due)
        with self.assertRaisesRegex(PublishError, 'working exercises or variants changed'):
            publish_week('Person', self.draft(due, name='Barbell Curl', review='kept'), due)
        result = publish_week('Person', self.draft(due, name='Barbell Curl', review='changed'), due)
        self.assertEqual(result['revision'], 1)

    def test_revisit_and_amend_preserve_completed_review(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        doc = self.draft(first, review='kept')
        result = publish_week('Person', doc, first)
        existing = json.loads(Path(result['prescription_path']).read_text())
        snapshot = self.snapshot('Person', '2026-01-06', '2026-01-05', existing=existing)
        self.assertFalse(snapshot['weekly_plan']['exercise_review']['required'])
        changed_session = copy.deepcopy(doc['sessions'][0])
        changed_session['exercises'][0]['sets'][0]['reps'] = 9
        result = publish_week('Person', {'replacements': [changed_session]}, snapshot, amend=True)
        amended = json.loads(Path(result['prescription_path']).read_text())
        self.assertEqual(amended['prescription']['exercise_review'], doc['exercise_review'])
        revision_snapshot = self.snapshot('Person', '2026-01-07', '2026-01-05', existing=amended)
        tampered = copy.deepcopy(amended['prescription'])
        tampered['as_of'] = '2026-01-07'
        tampered['exercise_review']['outcome'] = 'changed'
        with self.assertRaisesRegex(PublishError, 'must remain unchanged'):
            publish_week('Person', tampered, revision_snapshot)

    def test_legacy_snapshot_and_week_without_review_are_readable(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        first['weekly_plan'].pop('exercise_review')
        publish_week('Person', self.draft(first), first)
        later = self.snapshot('Person', '2026-02-15', '2026-02-16')
        self.assertEqual(later['weekly_plan']['exercise_review']['state'], 'initial')
        self.assertTrue(later['weekly_plan']['exercise_review']['required'])

    def test_conflicting_review_does_not_reset_clock(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        result = publish_week('Person', self.draft(first, review='kept'), first)
        path = Path(result['prescription_path'])
        other = json.loads(path.read_text())
        other['prescription']['exercise_review']['reason'] = 'A different review.'
        other['digest'] = _prescription_digest(other['prescription'])
        fork = path.with_name(f"2026-01-05-r0001-{other['digest']}.json")
        fork.write_text(json.dumps(other))
        revisions = read_week_revisions('Person')
        self.assertEqual(latest_published_weeks('Person', date(2026, 1, 11), revisions=revisions), [])
        status = self.snapshot('Person', '2026-01-11', '2026-01-12')['weekly_plan']['exercise_review']
        self.assertEqual(status['state'], 'initial')
        self.assertTrue(status['required'])

    def test_session_count_change_does_not_assert_a_review_swap(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        publish_week('Person', self.draft(first, review='kept'), first)
        due = self.snapshot('Person', '2026-02-15', '2026-02-16')
        due['weekly_plan']['session_count'] = 2
        doc = self.draft(due, review='kept')
        second = copy.deepcopy(doc['sessions'][0])
        second.update(id='b', exercises=[{'name': 'Barbell Curl', 'sets': [{'reps': 8}]}])
        doc['sessions'].append(second)
        self.assertEqual(publish_week('Person', doc, due)['revision'], 1)

    def test_changed_claim_rejected_for_identical_exercises_even_if_session_count_changes(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        publish_week('Person', self.draft(first, review='kept'), first)
        due = self.snapshot('Person', '2026-02-15', '2026-02-16')
        due['weekly_plan']['session_count'] = 2
        doc = self.draft(due, review='changed')
        second = copy.deepcopy(doc['sessions'][0])
        second['id'] = 'b'
        doc['sessions'].append(second)
        with self.assertRaisesRegex(PublishError, 'no working exercise'):
            publish_week('Person', doc, due)

    def test_completing_deferred_review_compares_current_week(self):
        for outcome in ('kept', 'changed'):
            with self.subTest(outcome=outcome):
                person = 'Person' + outcome
                first = self.snapshot(person, '2026-01-04', '2026-01-05')
                publish_week(person, self.draft(first, review='kept'), first)
                due = self.snapshot(person, '2026-02-15', '2026-02-16')
                saved = publish_week(person, self.draft(due, name='Barbell Curl', review='deferred'), due)
                current = json.loads(Path(saved['prescription_path']).read_text())
                revisit = self.snapshot(person, '2026-02-18', '2026-02-16', existing=current)
                draft = copy.deepcopy(current['prescription'])
                draft['as_of'] = '2026-02-18'
                draft['exercise_review'] = {'reviewed_on': '2026-02-18', 'outcome': outcome,
                                            'reason': 'Reviewed current week.'}
                if outcome == 'kept':
                    self.assertEqual(publish_week(person, draft, revisit)['revision'], 2)
                else:
                    with self.assertRaisesRegex(PublishError, 'no working exercise'):
                        publish_week(person, draft, revisit)

    def test_corrupt_prior_week_does_not_validate_against_older_fallback(self):
        for outcome in ('kept', 'changed'):
            with self.subTest(outcome=outcome):
                person = 'Person' + outcome
                first = self.snapshot(person, '2026-01-04', '2026-01-05')
                publish_week(person, self.draft(first, review='kept'), first)
                second = self.snapshot(person, '2026-02-15', '2026-02-16')
                previous = publish_week(person, self.draft(second, name='Barbell Curl', review='deferred'), second)
                Path(previous['prescription_path']).write_text('{')
                current = self.snapshot(person, '2026-02-22', '2026-02-23')
                # The older valid plan has a different exercise, but it is
                # not a trustworthy comparison for the damaged prior week.
                result = publish_week(person, self.draft(current, name='Barbell Curl', review=outcome), current)
                self.assertEqual(result['revision'], 1)

    def test_variant_change_counts_when_same_exercise_name(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        doc = self.draft(first, review='kept')
        doc['sessions'][0]['exercises'][0]['variant'] = 'Alternating'
        publish_week('Person', doc, first)
        due = self.snapshot('Person', '2026-02-15', '2026-02-16')
        change = self.draft(due, review='changed')
        change['sessions'][0]['exercises'][0]['variant'] = 'Simultaneous'
        self.assertEqual(publish_week('Person', change, due)['revision'], 1)

    def test_status_ignores_future_and_superseded_reviews(self):
        def rec(start, written, outcome, reviewed):
            return {'prescription': {'week_start': start, 'as_of': written,
                    'exercise_review': {'reviewed_on': reviewed, 'outcome': outcome}}}
        known = [rec('2026-01-05', '2026-01-04', 'kept', '2026-01-04'),
                 rec('2026-03-02', '2026-01-11', 'kept', '2026-01-11'),
                 rec('2026-01-12', '2026-02-20', 'changed', '2026-02-20')]
        status = review_status(date(2026, 2, 15), '2026-02-16', known)
        self.assertEqual(status['last_reviewed_on'], '2026-01-04')
        self.assertEqual(status['state'], 'due')
        self.assertFalse(review_status(date(2026, 2, 15), '2026-02-16', known,
                                       existing_week={'revision': 1})['required'])
        incomplete = review_status(date(2026, 2, 15), '2026-02-16', [],
                                   history_incomplete=True)
        self.assertEqual(incomplete['state'], 'initial')
        self.assertTrue(incomplete['history_incomplete'])

    def test_stale_snapshot_still_protects_review_revision(self):
        first = self.snapshot('Person', '2026-01-04', '2026-01-05')
        doc = self.draft(first, review='kept')
        publish_week('Person', doc, first)
        modified = copy.deepcopy(doc)
        modified['sessions'][0]['exercises'][0]['sets'][0]['reps'] = 9
        with self.assertRaises(PublishError) as error:
            publish_week('Person', modified, first)
        self.assertEqual(error.exception.kind, 'stale_snapshot')

    def test_novel_sibling_loads_are_not_coaching_recommendations(self):
        raw = {'weekly_plan': {}, 'next_dose': {'exercises': [
                {'exercise': 'Chest Press Machine', 'load_kg': 42}]},
               'rotation_candidates': {'target_reps': 10, 'novelty_discount': 0.85,
                   'derivation': 'sibling transfer', 'candidates': [
                       {'exercise': 'Incline Chest Press Machine', 'pattern': 'CHEST/Push',
                        'load_kg': 75, 'ref': 'Chest Press Machine', 'ref_e1rm_kg': 100,
                        'transfer': 1, 'confidence': 'medium', 'load_basis': 'like_for_like'},
                       {'exercise': 'Push-Up', 'load_kg': None, 'load_basis': 'bodyweight'}]}}
        before = copy.deepcopy(raw)
        compact = coach_context(raw)
        candidate = compact['rotation_candidates']['candidates'][0]
        self.assertNotIn('load_kg', candidate)
        self.assertNotIn('ref_e1rm_kg', candidate)
        self.assertNotIn('transfer', candidate)
        self.assertNotIn('confidence', candidate)
        self.assertEqual(candidate['load_basis'], 'effort_based')
        self.assertEqual(compact['rotation_candidates']['candidates'][1]['load_basis'], 'bodyweight')
        self.assertNotIn('novelty_discount', compact['rotation_candidates'])
        self.assertEqual(compact['next_dose']['exercises'][0]['load_kg'], 42)
        self.assertEqual(raw, before)

        raw['rotation_candidates']['coach_candidates'] = [
            {'exercise': 'Cable Chest Press', 'pattern': 'CHEST/Push',
             'equipment': 'Cable', 'eligibility': 'requires_context_review',
             'load_basis': 'effort_based'}]
        compact = coach_context(raw)
        self.assertEqual(compact['rotation_candidates']['candidates'][0]['exercise'],
                         'Cable Chest Press')
        self.assertNotIn('coach_candidates', compact['rotation_candidates'])
