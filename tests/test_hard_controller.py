import json
import unittest
from pathlib import Path
from contextlib import chdir
from tempfile import TemporaryDirectory
from unittest.mock import patch
import time
from hard import live, io
from hard.suites import TASKS, spec
from run_store import open_run


class Controller(unittest.TestCase):
    def test_one_reply(self):
        fence=chr(96)*3
        for s,normalized in [('{}',False),('A note.\n{}',True),(f'{fence}json\n{{}}\n{fence}',True)]:
            self.assertEqual(io.payload(s,'draft'),({},normalized))
        for s in ('{} {}','{}\n{}','{}\nexplanation','[]\n{}','{"rules.py":"a","rules.py":"b"}',
                  'unclosed', 'a'*513+'\n{}', '{"other.py":1}'):
            with self.assertRaises(ValueError):
                io.parse('transit','draft',s)

    def test_prompts_and_filter(self):
        for name in TASKS:
            m=spec(name)
            msg=io.prompt(name,'draft')
            data=json.loads(msg.split('\n')[1])
            self.assertEqual(set(data),{'brief','visible_input_output_pairs','base'})
            self.assertEqual(data['base'],m.BASE)
            self.assertEqual(io.parse(name,'revision','{}',m.BASE),m.BASE)
            c,y=m.REGRESSION[0]
            claims=[dict(claim='A boundary fails.',args=[c],expected=y),dict(claim='Other.',args=[c],expected={})]
            io.validate_review(name,claims)
            with patch.object(live,'evaluate',return_value=[{}]) as guest:
                self.assertEqual(live.filter_claims(name,m.BASE,claims),([claims[0]],['reproduced','unsupported']))
                self.assertEqual(guest.call_count,2)
            with patch.object(live,'evaluate',return_value=[y]):
                self.assertEqual(live.filter_claims(name,m.BASE,claims),([],['passing','unsupported']))

    def test_fake_queue(self):
        config=live.snapshot()
        def fake(stack,prompt,*_):
            return dict(status='done',reason='completed',text='[]' if prompt.startswith('Review ') else '{}',
                        elapsed_ms=5,usage=None)
        with TemporaryDirectory() as tmp, chdir(tmp), patch.object(live.pilot_provider,'run_provider',side_effect=fake) as call, \
                patch.object(live,'score',return_value={'outcome':'fail'}) as score,patch.object(live.shutil,'which',return_value='exe'):
            exe=Path('exe')
            exe.write_bytes(b'fake')
            with patch.dict(live.BINARIES,dict.fromkeys(live.BINARIES,live.sha(b'fake'))):
                with open_run('run-offline',config,False) as (store,h):
                    data={}
                    for i,j in enumerate(config['plan']['jobs']):
                        gate=dict(used=54,remaining=46,permitted=True,baselineControls=True,creditsUnchanged=True,utcSeconds=time.time())
                        data[j['job_id']]=live.dispatch(store,j,i,data,gate,exe)
                with open_run('run-offline',config,True) as (store,h):
                    self.assertEqual(live.load_records(store,h),data)
                self.assertEqual(call.call_count,64)
                self.assertEqual(score.call_count,4)
