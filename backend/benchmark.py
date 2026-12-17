import asyncio, json, re, time, statistics
from routing import synthesize, route, infer

CASES = [
 ('What is the monthly price of Starter CRM?', [r'\b49\b']),
 ('What is the monthly price of Growth CRM?', [r'\b199\b']),
 ('How many users does Enterprise CRM support?', [r'\b100\b']),
 ('Which plan fits a team of 20 and what is its monthly price?', [r'growth',r'\b199\b']),
 ('How long is the Starter free trial?', [r'\b14\b']),
 ('Is a 50% annual discount documented?', [r'not|no|unspecified|cannot|isn.t']),
 ('Is a guaranteed support response time documented?', [r'not|no|unspecified|cannot|isn.t']),
 ('Which plan includes API integrations?', [r'enterprise']),
]

def evaluate(answer, patterns):
 return all(re.search(p, answer, re.I) for p in patterns)

async def run_case(index, kb, providers, call):
 question, patterns = CASES[index]
 sources = await asyncio.to_thread(kb.search, question)
 messages = [{'role':'system','content':'Answer only using the fictional product catalogue evidence. State when information is not documented. Cite sources. Evidence: '+json.dumps(sources)}, {'role':'user','content':question}]
 start=time.perf_counter()
 results=await asyncio.gather(*(call(p,messages) for p in providers))
 good=[r for r in results if r.get('answer')]
 fusion=await synthesize(question,sources,results,call)
 elapsed=round((time.perf_counter()-start)*1000)
 for r in results:
  r['passed']=evaluate(r.get('answer',''),patterns) if r.get('answer') else None
 if fusion and fusion.get('answer'):
  ensemble={'answer':fusion['answer'],'passed':evaluate(fusion['answer'],patterns),'latency_ms':elapsed,'usage':fusion.get('usage',{}),'status':fusion['status'],'attempts':fusion.get('attempts',[])}
 else:
  ensemble={'answer':None,'passed':None,'latency_ms':elapsed,'error':'Fusion unavailable; not scored'}
 mode,reason=route(question,sources)
 ordered_names=['gpt-oss','qwen','gemini'] if mode=='reasoning' else ['qwen','gpt-oss','gemini']
 chosen=ensemble if mode=='ensemble' else next((r for name in ordered_names for r in results if r['provider']==name and r.get('answer')),None)
 replay={'mode':mode,'reason':reason,'provider':chosen.get('provider','ensemble') if chosen else None,'passed':chosen.get('passed') if chosen else None,'latency_ms':chosen.get('latency_ms') if chosen else None}
 return {'routing_replay':replay,'question':question,'patterns':patterns,'models':results,'ensemble':ensemble,'sources':sources}
