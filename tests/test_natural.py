import json
import unittest
from collections import Counter

from natural import bank, plan, score
from natural.live import snapshot


class HistoricalRegressions(unittest.TestCase):
    def test_schedule(self):
        cfg=snapshot()
        evidence=json.loads((bank.ROOT/'admission.json').read_bytes())
        self.assertEqual(cfg['limits']['maximum_extra_usd'],0)
        self.assertEqual(cfg['limits']['minimum_remaining'],45)
        sealed={k for k,v in evidence['items'].items() if v.get('sealed')}  # withheld second-wave pairs
        self.assertEqual(len(sealed),16)
        self.assertEqual(sealed,{j['key'] for j in cfg['plan']['jobs'] if j['wave']==2})
        self.assertEqual(set(evidence['items'])-sealed,{j['key'] for j in cfg['plan']['jobs'] if j['wave']==1})
        self.assertEqual(len({v['url'] for k,v in evidence['items'].items() if k not in sealed}),16)
        self.assertFalse(any({'url','parent','evidence'}&set(evidence['items'][k]) for k in sealed))
        prompts=set()
        for item in evidence['items'].values():
            self.assertFalse(item['mismatches']['after'])
            self.assertGreaterEqual(min(item['mismatches']['before']),item['visible'])
            prompts.update(m['prompt'] for m in item['versions'].values())
        self.assertEqual(len(prompts),64)
        jobs=cfg['plan']['jobs']
        self.assertEqual(len(set((j['key'],j['label'],j['stack']) for j in jobs)),128)
        for i in (0,64):
            half=jobs[i:i+64]
            self.assertEqual(len(set(j['key'] for j in half)),16)
            self.assertEqual(len(set(j['key'].split('-')[0] for j in half)),6)
            self.assertEqual(sorted(Counter((j['label'],j['stack']) for j in half).values()),[16]*4)

    def test_ledger(self):
        cfg=snapshot()
        ledger=json.loads((bank.ROOT/'wave1.json').read_bytes())
        rows=ledger['rows']
        previous=''
        for j,r in zip(cfg['plan']['jobs'][:64],rows,strict=True):
            for k in ('job_id','key','stack','label'):
                self.assertEqual(j[k],r[k])
            self.assertLessEqual(previous,r['command_start'])
            previous=r['command_end']
            self.assertTrue(r['monitoring']['inside'])
            self.assertIs(r['monitoring']['above_floor'],True)
            for f in r['findings']:
                self.assertNotEqual(f[r['label']],f['expected_sha256'])
                if f['verdict']=='witness':
                    self.assertEqual(r['label'],'before')
                    self.assertEqual(f['after'],f['expected_sha256'])
                else:
                    self.assertEqual(f['before'],f['after'])
        self.assertEqual(score.signal(rows),ledger['summary'])
        self.assertFalse(ledger['summary']['signal'])
        for side in ledger['summary']['by_tool'].values():
            self.assertEqual((side['witnesses'],side['after_flag']),(16,2))

    def test_signal(self):
        self.assertIsNone(score.decode('[{"case": 1, "case": 2}]'))
        self.assertEqual(score.decode("[]"),[])
        row=dict(stack='claude',label='before',key='a',status='flag',findings=[dict(verdict='passing')])
        self.assertTrue(score.signal([row])['signal'])
        row['findings'][0]['verdict']='witness'
        rows=[row,dict(row,stack='codex',status='empty',findings=[])]
        self.assertFalse(score.signal(rows)['signal'])
        self.assertTrue(score.signal(rows+[dict(r,key='b') for r in rows])['signal'])
