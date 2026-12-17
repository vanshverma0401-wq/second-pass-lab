import unittest
from repair.check import reference,verdict,select,Unclear

class IndependentChecks(unittest.TestCase):
    def test_contract(self):
        t='dotenv-records'
        self.assertEqual(reference(t,'\ufeffx: bad\r\nexport = red # text\na=#x'),
                         [[None,'x: bad\r\n',1,True],['export','red',2,False],['a','#x',3,False]])
        self.assertEqual(reference(t,'x= # note'),[['x','',1,False]])
        with self.assertRaises(Unclear):
            reference('dotenv-first','a=# x')

    def test_decisions(self):
        t='dotenv-first'
        y=[['a','1',1,False]]
        x=dict(case='a=1',expected=y)
        self.assertEqual(verdict(t,x,[],[]),'confirmed')
        self.assertEqual(verdict(t,x,y,y),'passes')
        self.assertEqual(verdict(t,x,y,[]),'unstable')
        self.assertEqual(verdict(t,dict(x,expected=[['a','1',True,0]]),[],[]),'wrong_expected')
        self.assertEqual(verdict(t,dict(x,case='a=# x'),[],[]),'abstain')

    def test_pairing(self):
        opts={'':[0,0],'A':[1,0],'AB':[1,2]}
        args=(opts,[dict(expected=1),dict(expected=2)],['confirmed','abstain'])
        self.assertEqual([select(*args,m) for m in ('none','verified','all')],['','A','AB'])
