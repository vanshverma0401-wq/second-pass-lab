"""No guest, model or private capture required for these contract and accounting tests."""
from collections import Counter
from itertools import product
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from crosscheck import trial
from crosscheck.alternate import check
from crosscheck.audit import compare, losses
from crosscheck.decisions import choose, verdict
from crosscheck.generate import sample, SIZE, SCREEN
from crosscheck.oracle import reference, Unsupported
from natural import bank
from pilot_live import fingerprint
from run_store import canonical, freeze


def cohort():
    return sorted({r['key'] for r in json.loads((bank.ROOT/'wave1.json').read_bytes())['rows']
                   if not r['key'].startswith('dotenv-')})


class Contracts(TestCase):
    def test_admitted_examples_and_alternate(self):
        from importlib import import_module
        self.assertEqual(len(cohort()),14)
        for key in cohort():
            slug, name = key.split('-',1)
            cases = import_module('natural.'+slug).CASES
            d = next(t for t in cases if t['name']==name)
            for x, expected in d['visible']+d['hidden']:
                with self.subTest(key=key,case=x):
                    self.assertEqual(canonical(reference(key,x)),canonical(expected))
                    self.assertEqual(canonical(check(key,x)),canonical(expected))

    def test_generated_samples_and_exclusion(self):
        for k in cohort():
            with self.subTest(k=k):
                screen = sample(k,-1,set())
                xs = sample(k,123456,set())
                self.assertEqual(len({canonical(x) for x in screen+xs}),SIZE+SCREEN)
                omitted = {canonical(x) for x in xs[:8]}
                rerolled = sample(k,123456,omitted)
                self.assertFalse(omitted.intersection(map(canonical,rerolled)))
                self.assertEqual(sample(k,123456,set()),xs)
                for x in screen+xs:
                    self.assertEqual(canonical(reference(k,x)),canonical(check(k,x)))

    def test_multiple_prefixes_and_epochs(self):
        self.assertTrue(reference('packaging-prefix',['0!1.2.0','1.2']))
        self.assertFalse(reference('packaging-prefix',['2!1.0','1']))
        versions = ['1','1.0a1','1.1b2','1']
        self.assertEqual(reference('packaging-select',['>=1',versions,True]),[0,2,3])
        self.assertEqual(reference('packaging-select',['',versions,False]),[0,3])

    def test_types_limits_and_ambiguous_rounding(self):
        for key,x in [('boltons-progression',dict(start=True,stop=4,step=1)),
                      ('boltons-progression',dict(start=1,stop=4,step=0.33)),
                      ('semver-version-precedence',['03.2.1','1.2.3']),
                      ('iters-selection-rank',[[True],[1],False]),
                      ('humanize-metric-display',9995),('humanize-metric-display',0),
                      ('humanize-mixed-fraction',float('nan')),
                      ('iters-progression-slice',[[1,5,1],[None,None,0]])]:
            with self.assertRaises(Unsupported):
                reference(key,x)

    def test_negative_sign_and_carry(self):
        for value,target in [(9996,'10.0 kW'),(-999999999,'-1.00 GW'),(10,'10.0 W')]:
            self.assertEqual(reference('humanize-metric-display',value),target)
        for value,target in [(-0.000001,'0'),(-3.5,'-3 1/2'),(-2.99999,'-3')]:
            self.assertEqual(reference('humanize-mixed-fraction',value),target)

    def test_first_rank_with_duplicates_and_nulls(self):
        for a,b in product(range(4),repeat=2):
            for pool in product([0,None],repeat=a):
                for chosen in product([0,None],repeat=b):
                    for reuse in (False,True):
                        x = [list(pool),list(chosen),reuse]
                        self.assertEqual(reference('iters-selection-rank',x),check('iters-selection-rank',x))


class Decisions(TestCase):
    def test_typed_evidence(self):
        key = 'packaging-prefix'
        c = dict(case=['1.2.0','1.2'],expected=True)
        self.assertEqual(verdict(key,c,False,False),'confirmed')
        self.assertEqual(verdict(key,c,True,True),'passes')
        self.assertEqual(verdict(key,c,True,1),'unstable')
        self.assertEqual(verdict(key,dict(c,expected=1),False,False),'wrong_expected')
        self.assertEqual(verdict(key,dict(c,case=[]),False,False),'abstain')

    def test_verified_and_screened_routes(self):
        a = dict(decision='confirmed',old=False,new=True)
        b = dict(decision='wrong_expected',old=False,new=True)
        self.assertEqual(choose([],0),dict(none=False,all=False,verified=False,screened=False))
        self.assertEqual(choose([a],1),dict(none=False,all=True,verified=True,screened=False))
        self.assertEqual(choose([b],0),dict(none=False,all=True,verified=False,screened=False))
        self.assertEqual(choose([a,dict(b,new=False)],0),
                         dict(none=False,all=False,verified=True,screened=True))
        self.assertFalse(any(choose([dict(a,new=False)],0).values()))

    def test_event_codes_match_both_directions(self):
        with mock.patch.object(bank,'execute',side_effect=[[True,True,False,False],[True,False,True,False]]):
            row = trial.score_pair('packaging-prefix',dict(before={},after={}),[['1','1']]*4)
        self.assertEqual(row['state'],'0123')
        self.assertEqual(set(row['witness']),{'regression','repair'})
        totals = Counter(unchanged_pass=11,regression=2,repair=8,unchanged_fail=5)
        self.assertEqual([losses(totals,s,change) for s in trial.SIDES for change in (False,True)],
                         [13,7,7,13])
        picked = choose([dict(decision='wrong_expected',old=False,new=True)],0)
        rows = {'x':[dict(accept=picked,side='after')]*2}
        comparison = compare(dict(x=totals),rows)
        self.assertEqual(comparison['by_review'],{'better':2})
        self.assertEqual(comparison['by_pair'],{'better':1})
        self.assertEqual(comparison['changed_decisions'],2)


class Checkpoints(TestCase):
    def test_chain_duration_and_missing_block(self):
        plan = dict(paired={'p':{}},duration=7200,size=SIZE)
        with TemporaryDirectory() as folder:
            root = Path(folder)
            dest = root/'blocks'
            dest.mkdir()
            block = dict(index=0,previous=fingerprint(plan),ns=7199*10**9,
                         rows={'p':{'state':'2'*SIZE}})
            freeze(dest/'000000.json',canonical(block))
            info = trial.summary(plan,*trial.restore(root,plan))
            self.assertFalse(info['finished'])
            self.assertEqual(info['totals']['p']['repair'],SIZE)
            last = dict(block,index=1,previous=fingerprint(block),ns=10**9)
            freeze(dest/'000001.json',canonical(last))
            info = trial.summary(plan,*trial.restore(root,plan))
            self.assertTrue(info['finished'])
            self.assertEqual(info['evaluations'],4*SIZE)
            (dest/'000000.json').rename(dest/'missing')
            with self.assertRaises(ValueError):
                trial.restore(root,plan)

    def test_drift_rejected(self):
        for data in ['1'*(SIZE-1),'4'*SIZE]:
            with self.assertRaises(ValueError):
                trial.account({'p':Counter()},{'p':{'state':data}})
        with self.assertRaises(ValueError):
            trial.account({'p':Counter()},{})

    def test_incomplete_audit_rejected(self):
        from crosscheck.audit import audit
        with TemporaryDirectory() as folder:
            root = Path(folder)
            freeze(root/'plan.json',canonical({}))
            freeze(root/'summary.json',canonical(dict(finished=False)))
            with self.assertRaisesRegex(ValueError,'incomplete'):
                audit(root)


class PublishedEvidence(TestCase):
    """Check aggregate evidence without the historical repositories or private logs."""

    @classmethod
    def setUpClass(cls):
        cls.report = json.loads((trial.DOCS/'results.json').read_bytes())

    def test_counts_exposures_and_replay(self):
        r = self.report
        s = r['summary']
        self.assertTrue(s['finished'])
        self.assertGreaterEqual(s['nanoseconds'],7200*10**9)
        self.assertEqual(r['guest_replay'],[0,s['blocks']//2,s['blocks']-1])
        self.assertEqual(sorted(s['totals']),cohort())
        for key in cohort():
            counts, unique = s['totals'][key],r['distinct'][key]
            self.assertEqual(sum(counts.values()),s['blocks']*SIZE)
            self.assertTrue(all(0<=v<=counts[k] for k,v in unique.items()))
        self.assertEqual(s['evaluations'],sum(sum(c.values()) for c in s['totals'].values())*2)
        self.assertEqual(r['post_lock_checks']['alternate_expectations'],s['evaluations']//2)
        self.assertEqual(r['post_lock_checks']['distinct_task_inputs'],
                         sum(sum(c.values()) for c in r['distinct'].values()))

    def test_archived_reviews_and_control_separation(self):
        r = self.report
        saved = json.loads((bank.ROOT/'wave1.json').read_bytes())['rows']
        ledger = {t['job_id']:t for t in saved if t['key'] in cohort()}
        actual = Counter()
        for k,rows in r['reviews'].items():
            for row in rows:
                source = ledger.pop(row['job'])
                self.assertEqual((k,row['side'],row['stack'],row['receipt']),
                                 (source['key'],source['label'],source['stack'],source['reply_sha256']))
                self.assertEqual(len(row['evidence']),len(source['findings']))
                actual.update(v['decision'] for v in row['evidence'])
        self.assertFalse(ledger)
        self.assertEqual(actual,r['review_verdicts'])
        t = {k:Counter(vals) for k,vals in r['summary']['totals'].items()}
        self.assertEqual(compare(t,r['reviews']),r['verified_vs_all'])
        self.assertEqual(compare(t,r['reviews'],'screened','verified'),r['screened_vs_verified'])
        self.assertEqual(compare(t,r['reviews'],'verified','none'),r['verified_vs_none'])
        self.assertEqual(compare(t,r['controls']),r['control_only'])
        self.assertTrue(all(len(group)==1 and group[0]['decision']=='wrong_expected'
                            for group in r['controls'].values()))
