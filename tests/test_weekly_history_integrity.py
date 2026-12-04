"""Conflicting and malformed prescription history must not be used silently."""
import copy
import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

from workout_coach.lib.adherence import build_adherence, load_plans
from workout_coach.lib.weekly_prescription import (
    PublishError, _prescription_digest, latest_published_weeks, publish_week,
    read_week_revisions, week_history_issues,
)


class WeeklyHistoryIntegrityTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        p = patch('shared.person_paths.WORKOUT_TRACKER_ROOT', self.root)
        p.start()
        self.addCleanup(p.stop)
        self.doc = {'week_start': '2026-11-23', 'week_end': '2026-11-29',
                    'as_of': '2026-11-22', 'sessions': [{
                        'id': 'a', 'date': '2026-11-23', 'type': 'Strength',
                        'duration_min': 45, 'exercises': [{
                            'name': 'Flat Barbell Bench Press', 'sets': [{'reps': 8}],
                        }],
                    }]}
        self.tracker = {'weekly_plan': {'week_start': '2026-11-23',
                        'week_end': '2026-11-29', 'as_of': '2026-11-22',
                        'session_count': 1, 'session_target_min': 45}}

    def publish(self):
        result = publish_week('Person', self.doc, self.tracker)
        return Path(result['prescription_path'])

    def test_equal_revision_with_different_content_is_not_selected_or_publishable(self):
        original = self.publish()
        record = json.loads(original.read_text())
        conflict = copy.deepcopy(record)
        conflict['prescription']['sessions'][0]['exercises'][0]['name'] = 'Barbell Row'
        conflict['digest'] = _prescription_digest(conflict['prescription'])
        other = original.with_name(f"2026-11-23-r0001-{conflict['digest']}.json")
        other.write_text(json.dumps(conflict))
        revisions = read_week_revisions('Person')
        self.assertIn('conflicting weekly history: revision 1',
                      week_history_issues(revisions, '2026-11-23'))
        self.assertEqual(latest_published_weeks('Person', date(2026, 11, 23), revisions=revisions), [])
        self.assertEqual(load_plans('Person', date(2026, 11, 23), revisions=revisions), [])
        with self.assertRaises(PublishError) as failure:
            publish_week('Person', self.doc, self.tracker)
        self.assertEqual(failure.exception.kind, 'history_conflict')

    def test_future_conflict_does_not_change_earlier_history_reads(self):
        self.doc['as_of'] = self.tracker['weekly_plan']['as_of'] = '2026-11-23'
        original = self.publish()
        record = json.loads(original.read_text())
        future = copy.deepcopy(record)
        future['prescription']['as_of'] = '2026-11-25'
        future['prescription']['sessions'][0]['exercises'][0]['name'] = 'Barbell Row'
        future['digest'] = _prescription_digest(future['prescription'])
        other = original.with_name(f"2026-11-23-r0001-{future['digest']}.json")
        other.write_text(json.dumps(future))
        revisions = read_week_revisions('Person')

        before = date(2026, 11, 24)
        known = latest_published_weeks('Person', before, revisions=revisions)
        self.assertEqual([x['digest'] for x in known], [record['digest']])
        self.assertEqual(len(load_plans('Person', before, revisions=revisions)), 1)
        self.assertFalse(week_history_issues(revisions, '2026-11-23', as_of=before))

        after = date(2026, 11, 25)
        self.assertEqual(latest_published_weeks('Person', after, revisions=revisions), [])
        self.assertEqual(load_plans('Person', after, revisions=revisions), [])
        self.assertTrue(week_history_issues(revisions, '2026-11-23', as_of=after))
        # A write must inspect all existing files, regardless of snapshot date.
        with self.assertRaises(PublishError) as failure:
            publish_week('Person', self.doc, self.tracker)
        self.assertEqual(failure.exception.kind, 'history_conflict')

    def test_exact_duplicate_copy_does_not_create_conflict(self):
        original = self.publish()
        duplicate = original.with_name(original.stem + '-copy.json')
        duplicate.write_bytes(original.read_bytes())
        revisions = read_week_revisions('Person')
        self.assertEqual(week_history_issues(revisions, '2026-11-23'), [])
        self.assertEqual(len(latest_published_weeks('Person', date(2026, 11, 23), revisions=revisions)), 1)
        self.assertEqual(publish_week('Person', self.doc, self.tracker)['revision'], 1)

    def test_filename_binds_revision_and_checksum(self):
        path = self.publish()
        record = json.loads(path.read_text())
        record['revision'] = 27  # The body digest alone cannot detect this.
        path.write_text(json.dumps(record))
        revisions = read_week_revisions('Person')
        self.assertIsNone(revisions[0][1])
        self.assertTrue(week_history_issues(revisions, '2026-11-23'))
        # If this was the only saved week, default planning may begin later
        # in the same week; that must not bypass the corrupted history.
        self.assertTrue(week_history_issues(revisions, '2026-11-25'))
        self.assertFalse(week_history_issues(revisions, '2026-11-30'))
        with self.assertRaises(PublishError) as failure:
            publish_week('Person', self.doc, self.tracker)
        self.assertEqual(failure.exception.kind, 'history_conflict')

    def test_invalid_calendar_window_and_empty_adherence_window_are_safe(self):
        path = self.publish()
        record = json.loads(path.read_text())
        record['prescription']['as_of'] = '2026-11-30'
        record['digest'] = _prescription_digest(record['prescription'])
        renamed = path.with_name(f"2026-11-23-r0001-{record['digest']}.json")
        path.unlink()
        renamed.write_text(json.dumps(record))
        revisions = read_week_revisions('Person')
        self.assertIsNone(revisions[0][1])
        # A caller-supplied plan without an answerable time window must not crash.
        plan = {'plan_date': '2026-12-10', 'effective_end': '2026-12-09', 'workouts': []}
        self.assertIsNone(build_adherence('Person', [], {}, date(2026, 12, 10), plans=[plan]))

    def test_wellness_only_session_is_not_strength_work(self):
        for name in ('Yoga', 'Stretching'):
            with self.subTest(name=name):
                draft = copy.deepcopy(self.doc)
                draft['sessions'][0]['exercises'][0]['name'] = name
                with self.assertRaises(PublishError) as failure:
                    publish_week('Person', draft, self.tracker)
                self.assertTrue(any('wellness' in issue for issue in failure.exception.issues))


if __name__ == '__main__':
    unittest.main()
