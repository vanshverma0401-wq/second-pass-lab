"""Portable replay of the parser repair trial against the frozen reference values."""
import json
import unittest

from repair import quick


class QuickReplay(unittest.TestCase):
    def test_programs_match_the_frozen_plan(self):
        built = quick.programs()
        self.assertEqual(len(built), 10)
        reference = json.loads((quick.DOCS/'quick-check.json').read_bytes())
        chosen = {name for row in reference['rows'] for name in row['choices'].values()}
        self.assertEqual(chosen, set(built))

    def test_first_blocks_match_the_frozen_chain(self):
        reference = json.loads((quick.DOCS/'quick-check.json').read_bytes())
        result = quick.replay(reference['blocks'])
        self.assertEqual(quick.check(result), [])
        self.assertEqual(result['evaluations'], 16*128*16)

    def test_recorded_choices_explain_the_published_table(self):
        reference = json.loads((quick.DOCS/'quick-check.json').read_bytes())
        report = json.loads((quick.DOCS/'results.json').read_bytes())
        self.assertEqual(reference['plan_sha256'], report['summary']['plan'])
        for row, published in zip(reference['rows'], report['matched'], strict=True):
            self.assertEqual((row['job'], row['task'], row['side'], row['reviewer']),
                             tuple(published[k] for k in ('job', 'task', 'side', 'reviewer')))
            kinds = [row['task'], 'compat'] if row['task'] == 'dotenv-first' else [row['task']]
            for kind in kinds:
                for arm, name in row['choices'].items():
                    self.assertEqual(published[kind][arm], report['summary']['misses'][kind+'/'+name])

    def test_a_changed_snapshot_or_count_is_reported(self):
        reference = json.loads((quick.DOCS/'quick-check.json').read_bytes())
        result = quick.replay(1)
        self.assertTrue(quick.check(result))
        unverified = quick.verdict(result)  # a count without reference values is never a match
        self.assertIsNone(unverified['matches_frozen_evidence'])
        self.assertIs(unverified['compared_with_frozen_evidence'], False)
        self.assertIs(quick.verdict(quick.replay(reference['blocks']))['matches_frozen_evidence'], True)
        wrong = dict(blocks=reference['blocks'], misses=dict(reference['misses']), outputs=reference['outputs'])
        key = sorted(wrong['misses'])[0]
        wrong['misses'][key] += 1
        self.assertTrue(quick.check(wrong))
