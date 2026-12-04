"""Exercise identity and metadata used by coaching and logging."""
import tempfile
import unittest
from datetime import date
from pathlib import Path

from shared.exercises_database import DATABASE_PATH, _all_canonical_names, resolve_names
from workout_coach.lib.blocks import derived_starting_load, load_pattern_catalog
from workout_coach.lib.extract import load_exercises_db
from workout_coach.lib.constants import equipment_increment_kg
from workout_coach.lib.progression import build_next_dose


class CatalogSemanticsTests(unittest.TestCase):
    def test_all_canonical_exercises_have_coaching_metadata(self):
        # A name accepted by the publisher must not silently disappear from
        # the separate parser used for muscle mapping and dose candidates.
        canonical = {name.casefold() for name in _all_canonical_names()}
        metadata = load_exercises_db(DATABASE_PATH)
        self.assertEqual(canonical, set(metadata))
        back_extension = metadata['bed-edge back extension']
        self.assertEqual(back_extension['primary'], 'erectors')
        self.assertEqual(back_extension['synergists'], ['glutes', 'hamstrings'])
        self.assertTrue(back_extension['lengthened'])

    def test_length_marker_before_or_after_primary_note(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'catalog.md'
            path.write_text('## BACK\n### Other\n'
                            '- Before [DB] — +glutes ◆ (primary: erectors)\n'
                            '- After [DB] — +glutes (primary: erectors) ◆\n')
            db = load_exercises_db(path)
        for name in ('before', 'after'):
            self.assertEqual(db[name]['primary'], 'erectors')
            self.assertEqual(db[name]['synergists'], ['glutes'])
            self.assertTrue(db[name]['lengthened'])

    def test_leg_press_and_seal_row_are_not_misclassified(self):
        db = load_exercises_db(DATABASE_PATH)
        catalog = load_pattern_catalog(db)
        self.assertEqual(db['leg press']['primary'], 'quads')
        self.assertTrue(catalog['leg press']['is_compound'])
        self.assertEqual(catalog['leg press']['pattern'], catalog['vertical leg press']['pattern'])
        self.assertEqual(db['seal row']['equipment'], 'BB/DB')
        result = derived_starting_load('Seal Row', {}, catalog, db)
        self.assertEqual(result['load_basis'], 'no_reference')
        self.assertIsNone(result['load_kg'])

    def test_seal_row_progression_requires_specific_comparable_setup(self):
        db = load_exercises_db(DATABASE_PATH)
        catalog = load_pattern_catalog(db)
        rows = [{'date': '2026-10-10', 'exercise': 'Seal Row',
                 'reps': 10, 'kg': 30, 'notes': None} for _ in range(2)]

        def find(rows):
            data = build_next_dose(rows, catalog, [], None, {'policy': 'progress'},
                                   date(2026, 10, 14))
            return next(item for item in data['exercises'] if item['exercise'] == 'Seal Row')

        # A recorded load remains visible but cannot become a recommendation
        # when neither the old nor intended equipment type is established.
        ambiguous = find(rows)
        self.assertIsNone(ambiguous['load_kg'])
        self.assertEqual(ambiguous['last_load_kg'], 30)
        self.assertEqual(ambiguous['last_reps'], [10, 10])
        self.assertIn('Confirm the setup', ambiguous['basis'])
        # A generic dumbbell label still does not establish one vs two.
        single_or_pair = [{**r, 'gym': 'A', 'machine': 'dumbbell'} for r in rows]
        self.assertIsNone(find(single_or_pair)['load_kg'])
        # Explicit, comparable setups can retain normal progression.
        for setup, increment in (('barbell', 2.5), ('dumbbell pair', 4.0)):
            with self.subTest(setup=setup):
                result = find([{**r, 'gym': 'A', 'machine': setup} for r in rows])
                self.assertEqual(result['last_load_kg'], 30)
                self.assertEqual(result['increment_kg'], increment)
                self.assertIsNotNone(result['load_kg'])

    def test_ambiguous_names_do_not_resolve_to_an_invented_variant(self):
        results = resolve_names(['Dragon Flag', 'Elevated Hip Thrust',
                                 'Shoulder Elevated Hip Thrust'])
        self.assertEqual([item['status'] for item in results], ['unknown'] * 3)
        # An explicitly named variant is still accepted.
        self.assertEqual(resolve_names(['Tuck Dragon Flag'])[0]['canonical'],
                         'Tuck Dragon Flag')

    def test_added_options_have_their_own_identity_and_equipment(self):
        db = load_exercises_db(DATABASE_PATH)
        for name, muscle, equipment in (
            ('bodyweight reverse lunge', 'quads', 'BW'),
            ('dumbbell chest supported row', 'back', 'DB'),
            ('single-dumbbell seated calf raise', 'calves', 'DB'),
        ):
            with self.subTest(name=name):
                self.assertEqual(db[name]['primary'], muscle)
                self.assertEqual(db[name]['equipment'], equipment)
                self.assertFalse(db[name]['is_warmup'])
        self.assertEqual(equipment_increment_kg('DB', 'Single-Dumbbell Seated Calf Raise'), 2.0)

    def test_wellness_classification_and_legacy_warmups_are_distinct(self):
        db = load_exercises_db(DATABASE_PATH)
        self.assertTrue(db['yoga']['is_wellness'])
        self.assertTrue(db['stretching']['is_wellness'])
        # Existing records remain ambiguous; don't rewrite their meaning.
        self.assertTrue(db['bodyweight squat']['is_warmup'])
        self.assertTrue(db['glute bridge']['is_warmup'])


if __name__ == '__main__':
    unittest.main()
