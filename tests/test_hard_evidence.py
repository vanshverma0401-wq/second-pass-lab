"""Reconstruct the development cohort from shareable evidence. No participant calls."""
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import unittest

import analyze
from hard.plan import schedule
from hard.stress import cases
from hard.suites import TASKS, bank, oracle
from pilot.packages import sha, encode
from public_edition import frozen_sha


ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/hard'


def digest(x):
    return sha(encode(x))


class HardEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan = json.loads((DOCS/'plan.json').read_bytes())
        cls.report = json.loads((DOCS/'v06-analysis.json').read_bytes())
        cls.ledger = json.loads((DOCS/'v06-ledger.json').read_bytes())
        cls.by_id = {item['job_id']:item for item in cls.ledger}
        with (DOCS/'v06-scorecard.csv').open(newline='') as src:
            cls.rows = list(csv.DictReader(src))

    def test_sources_and_admission(self):
        self.assertEqual(self.plan,schedule())
        for path, expected in self.report['frozen'].items():
            self.assertEqual(frozen_sha((ROOT/path).read_bytes()),expected)  # public file, frozen hash
        self.assertEqual(sha((DOCS/'admission.json').read_bytes()),self.report['qualification_sha256'])
        for file in DOCS.glob('v06-*'):
            content=file.read_text()
            for term in ('/Users/', '/private/tmp', 'icloud.com', 'thread_id', 'accountId',
                         'session_id', 'access_token', 'response.json', 'stderr.txt'):
                self.assertNotIn(term,content)

    def test_slots_and_limits(self):
        self.assertEqual([r['job_id'] for r in self.ledger],[j['job_id'] for j in self.plan['jobs']])
        audit=self.report['audit']
        calls=[r for r in self.ledger if r['kind']!='score']
        self.assertEqual(Counter(r['stack'] for r in calls),{'claude':32,'codex':32})
        self.assertEqual(Counter(r['kind'] for r in calls),{'draft':8,'review':16,'revision':40})
        self.assertEqual(Counter(r['state'] for r in calls),{'done':64})
        self.assertEqual(audit['unique_sessions'],len(calls))
        self.assertTrue(all(0<r['elapsed_ms']<=300000 and r['above_floor'] is True for r in calls))
        for first,second in zip(self.ledger,self.ledger[1:]):
            self.assertLessEqual(datetime.fromisoformat(first['finished']),datetime.fromisoformat(second['started']))
        self.assertEqual(sum(r['observations'] for r in calls),audit['monitoring_samples'])
        self.assertEqual(sum(r['elapsed_ms'] for r in calls),audit['provider_elapsed_ms'])
        self.assertIs(audit['all_readings_above_floor'],True)
        for tool, fields in self.report['tools'].items():
            group=[r for r in calls if r['stack']==tool]
            self.assertEqual(fields['elapsed_ms'],sum(r['elapsed_ms'] for r in group))
            self.assertEqual(fields['turns'],len(group))
            counts=Counter()
            for r in group:
                counts.update(r['usage'])
            self.assertEqual(dict(counts),fields['tokens'])

    def test_block_hashes_and_outcomes(self):
        self.assertEqual(analyze.summarize(self.plan,self.rows),self.report['paired'])
        self.assertEqual(Counter(r['outcome'] for r in self.rows),{'pass':48})
        for t in TASKS:
            rows=[r for r in self.rows if r['task_id']==t]
            details=self.by_id[t+'/score']['suites']
            unique={}
            for r in rows:
                prefix=t+'/'+r['writer']+'/'
                key=prefix+r['arm']
                artifact=self.by_id[key]
                self.assertEqual(artifact['candidate_sha256'],r['draft_sha256'])
                self.assertEqual(r['outcome'],details[key]['outcome'])
                self.assertEqual(details[key]['checked'],dict(visible=6,regression=16,private=2048))
                self.assertFalse(any(details[key]['mismatches'].values()))
                self.assertEqual(unique.setdefault(r['draft_sha256'],details[key]),details[key])
                if r['arm'][0] in 'SX':
                    self.assertEqual(r['review_sha256'],self.by_id[prefix+'review-'+r['arm'][0]]['reply_sha256'])
            self.assertEqual(len(unique),2)
            self.assertEqual(digest(dict(details=details,rows=rows,distinct_patches=len(unique))),
                             self.report['replay'][t]['scoring_sha256'])
            self.assertEqual(self.report['replay'][t]['checked'],sum(sum(x['checked'].values()) for x in unique.values()))

    def test_extension_decision(self):
        self.assertEqual(len(self.report['feedback']),16)
        self.assertEqual(self.report['eligible_reviews'],[])
        self.assertEqual(self.report['normalized'],[])
        for row in self.report['feedback']:
            review=self.by_id[row['review']]
            self.assertEqual(review['claims'],0)
            self.assertEqual(review['forwarded'],0)
            self.assertFalse(row['measurable'] or row['feedback_changed'] or row['prompt_changed'])
            first=row['review'].replace('review-','')
            a,b=self.by_id[first],self.by_id[first+'F']
            self.assertEqual(a['prompt_sha256'],b['prompt_sha256'])
            self.assertEqual(a['delivered_sha256'],b['delivered_sha256'])
            self.assertEqual(a['delivered_sha256'],digest([]))
        for item in self.ledger:
            if item['kind']=='revision':
                self.assertEqual(item['reply_sha256'],digest({}))

    def test_additional_cases(self):
        extra=json.loads((DOCS/'v06-extra-checks.json').read_bytes())
        self.assertEqual(extra['generator_sha256'],sha((ROOT/'hard/stress.py').read_bytes()))
        for task in TASKS:
            data=extra['tasks'][task]
            pairs=[(c,oracle(task,c)) for c in cases(task)]
            self.assertEqual(data['bank_sha256'],digest(pairs))
            held={encode(c) for group in bank(task).values() for c,_ in group}
            unique={encode(c) for c,_ in pairs}
            self.assertEqual(len(unique),128)
            self.assertFalse(held & unique)
            self.assertEqual(data['overlap'],0)
            for writer in ('codex','claude'):
                draft=self.by_id[task+'/'+writer+'/D']
                self.assertEqual(data['drafts'][writer],dict(candidate_sha256=draft['candidate_sha256'],mismatches=0))
