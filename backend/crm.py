import json, os, time, httpx
from sqlalchemy import text
from pydantic import BaseModel, Field, ValidationError
from typing import Literal

class LeadPatch(BaseModel):
    name: str | None = Field(None,max_length=120)
    email: str | None = Field(None,max_length=254)
    company: str | None = Field(None,max_length=160)
    team_size: int | None = Field(None,ge=1,le=1000000)
    budget: str | None = Field(None,max_length=120)
    requirements: str | None = Field(None,max_length=1000)
    intent: Literal['exploring','evaluating','ready_to_buy'] | None = None
    timeline: str | None = Field(None,max_length=200)
    follow_up_requested: bool = False

FIELDS=['name','email','company','team_size','budget','requirements','intent','timeline']

def score(data):
    points=sum(w for k,w in [('email',15),('company',10),('team_size',10),('budget',20),('requirements',15),('timeline',10)] if data.get(k))
    points+= {'exploring':5,'evaluating':10,'ready_to_buy':20}.get(data.get('intent'),0)
    return points, 'Hot' if points>=75 else 'Warm' if points>=40 else 'Cold'

async def initialize(conn):
    await conn.execute(text('CREATE TABLE IF NOT EXISTS leads (session_id TEXT PRIMARY KEY, profile JSONB NOT NULL DEFAULT \'{}\', score INTEGER NOT NULL DEFAULT 0, qualification TEXT NOT NULL DEFAULT \'Cold\', updated_at TIMESTAMPTZ DEFAULT now())'))
    await conn.execute(text('CREATE TABLE IF NOT EXISTS followups (session_id TEXT PRIMARY KEY REFERENCES leads(session_id), status TEXT NOT NULL DEFAULT \'pending\', created_at TIMESTAMPTZ DEFAULT now())'))

async def extract_and_update(engine, session, message, history, providers):
    schema=LeadPatch.model_json_schema(); schema.pop('title',None)
    tool={'type':'function','function':{'name':'update_lead','description':'Record only explicit customer supplied sales details. Set follow_up_requested only for explicit requests for contact or a demo. Never infer a budget from product price. Omit unknown fields.','parameters':schema}}
    instructions='Extract facts from the latest customer message only. Prior user messages are context for resolving references. Do not use assistant claims as customer facts. Call update_lead only with information actually supplied by the customer. No external actions are permitted.'
    for key,model,url in providers:
        try:
            async with httpx.AsyncClient(timeout=18) as client:
                r=await client.post(url,headers={'Authorization':'Bearer '+key},json={'model':model,'messages':[{'role':'system','content':instructions},{'role':'user','content':json.dumps({'prior_customer_messages':history,'latest_message':message})}], 'tools':[tool],'tool_choice':{'type':'function','function':{'name':'update_lead'}}})
                r.raise_for_status(); calls=r.json()['choices'][0]['message'].get('tool_calls',[])
            args=next(c['function']['arguments'] for c in calls if c['function']['name']=='update_lead')
            patch=LeadPatch.model_validate_json(args); break
        except (httpx.HTTPError,ValueError,KeyError,IndexError,TypeError,StopIteration): continue
    else: return {'status':'unavailable','reason':'No valid tool call returned'}
    changes={k:v for k,v in patch.model_dump().items() if k in FIELDS and v is not None and v!=''}
    if 'email' in changes and (changes['email'] not in message or '@' not in changes['email']): changes.pop('email')
    async with engine.begin() as conn:
        await conn.execute(text("INSERT INTO leads(session_id) VALUES (:s) ON CONFLICT DO NOTHING"),{'s':session})
        old=(await conn.execute(text('SELECT profile FROM leads WHERE session_id=:s FOR UPDATE'),{'s':session})).scalar_one()
        profile=json.loads(old) if isinstance(old,str) else old
        profile.update(changes); points, qualification=score(profile)
        await conn.execute(text('UPDATE leads SET profile=CAST(:p AS jsonb), score=:n, qualification=:q, updated_at=now() WHERE session_id=:s'),{'p':json.dumps(profile),'n':points,'q':qualification,'s':session})
        if patch.follow_up_requested:
            await conn.execute(text('INSERT INTO followups(session_id) VALUES (:s) ON CONFLICT DO NOTHING'),{'s':session})
    return {'status':'updated','tool':'update_lead','provider_model':model,'profile':profile,'score':points,'qualification':qualification,'follow_up_requested':patch.follow_up_requested}
