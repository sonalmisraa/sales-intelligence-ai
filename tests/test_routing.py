import unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from routing import route,infer,synthesize
class Tests(unittest.IsolatedAsyncioTestCase):
 def test_routes(self):
  s=[{'score':.8}]
  self.assertEqual(route('What is the price?',s)[0],'fast')
  self.assertEqual(route('Compare plans',s)[0],'ensemble')
  self.assertEqual(route('API integration?',s)[0],'reasoning')
  self.assertEqual(route('Price?',[], 'auto')[0],'ensemble')
 async def test_failover(self):
  async def call(p,m): return {'provider':p,**({'answer':'ok'} if p=='gpt-oss' else {'error':'503'})}
  r=await infer(['gemini','qwen','gpt-oss'],[],'fast',call)
  self.assertEqual([x['provider'] for x in r],['qwen','gpt-oss'])
  inputs=[{'provider':'qwen','answer':'A'},{'provider':'gpt-oss','answer':'B'}]
  self.assertEqual((await synthesize('q',[],inputs,call))['status'],'fusion_retry')
  async def fail(p,m): return {'provider':p,'error':'503'}
  self.assertEqual((await synthesize('q',[],inputs,fail))['status'],'candidate_fallback')
  self.assertIsNone(await synthesize('q',[],[],fail))
if __name__=='__main__': unittest.main()
