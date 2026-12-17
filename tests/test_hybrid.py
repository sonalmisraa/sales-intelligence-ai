import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from hybrid import combine
class Hybrid(unittest.TestCase):
 def test_typo(self):
  docs=['email support','automated workflows and lead tracking','basic reporting']
  self.assertEqual(combine('automates workflows',docs,{0:.55,1:.49,2:.51})[0][0],1)
 def test_no_keywords(self):
  self.assertEqual(combine('unknown',['a','b'],{0:.3,1:.8})[0][0],1)
