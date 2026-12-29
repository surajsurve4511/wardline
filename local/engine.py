"""One local structured generation per facility, followed by source validation."""
import re
from datetime import datetime, timezone, timedelta
import httpx
from pydantic import BaseModel, ConfigDict, Field
from prompt import prompt
from intelligence import enrich,metrics,score,NOISE,clean_text,replacement,extract

MODEL='qwen2.5:3b'

class Analysis(BaseModel):
    model_config = ConfigDict(strict=True,extra='forbid')
    services:list[str] = Field(max_length=12)
    beds:int|None
    accreditation:str|None
    leader:str|None
    contact:str|None
    news:str|None
    question:str
    proposal:str

def now():
    return datetime.now(timezone.utc).replace(microsecond=0)

def infer(source):
    text=clean_text(source['text'])
    hints=extract(text)
    with httpx.Client(trust_env=False,timeout=240) as client:
        result=client.post('http://127.0.0.1:11434/api/chat',json={
            'model':MODEL,'stream':False,'format':Analysis.model_json_schema(),
            'messages':[{'role':'system','content':'You are a careful hospital operations analyst. Return only JSON.'},
                        {'role':'user','content':prompt(source['hospital'],text)+' Clinical terms for review: '+', '.join(hints[:10])}],
            'options':{'temperature':0,'num_ctx':4096,'num_predict':450,'repeat_penalty':1.12},
            'keep_alive':'10m'})
        result.raise_for_status()
        return Analysis.model_validate_json(result.json()['message']['content'])

def verify(raw,text):
    def present(s):
        return bool(s and s.strip() and re.search(r'(?<!\w)'+re.escape(s)+r'(?!\w)',text))
    facts={k:v if present(v) else None for k,v in raw.model_dump().items()
           if k in ('leader','contact','accreditation','news')}
    if not re.fullmatch(r'[\w.+-]+@[\w.-]+\.\w+',facts['contact'] or ''):
        facts['contact']=None
    if not re.search(r'\b(?:19|20)\d\d\b',facts['news'] or ''):
        facts['news']=None
    beds=raw.beds
    compact=text.replace(',','')
    if not beds or not 0<beds<100000 or not re.search(
            rf'(?:\b{beds}[- ]+beds?\b|\bbeds?\s*[:–-]?\s*{beds}\b)',compact,re.I):
        beds=None
    facts.update(services=raw.services,beds=beds)
    return enrich(text,facts)

def validate(draft,services):
    subject,body,follow=draft['subject'],draft['body'],draft['follow_up']
    if NOISE.search(' '.join((subject,body,follow))):
        raise ValueError('Remove nonclinical amenities from the draft.')
    if not (0<len(subject)<=130 and len(subject.splitlines())==1 and 0<len(body.split())<150 and follow.strip()):
        raise ValueError('Use a single short subject, 1–149 body words and a follow-up.')
    if not re.search(r'\bAI\b',body) or not re.search('claim|discharge',body,re.I):
        raise ValueError('Include AI and claims or discharge in the body.')
    for term in services:
        if all(re.search(r'(?<!\w)'+re.escape(term)+r'(?!\w)',s) for s in (subject,body)):
            return term
    raise ValueError('Keep one exact verified service in both subject and body.')

def build(source,raw,city,origin):
    facts=verify(raw,source['text'])
    points=score(facts)
    name=source['hospital']
    question=raw.question.strip()
    proposal=raw.proposal.strip()
    if not question.endswith('?') or not proposal or re.search(r'@|https?://|\d+%|\bDr\.',question+' '+proposal,re.I):
        proposal=''
    term=next((s for s in facts['services'] if s.lower() in question.lower()),facts['services'][0])
    draft={'subject':f'{term} | A discharge review question',
           'body':f'Hello {name} team,\n\nI saw {term} listed in your hospital profile. {question}\n\n{proposal}\n\nCould we walk through a sample claim together in ten minutes?\n\nSuraj Surve',
           'follow_up':f'Would a sample {term} claim and its supporting documents be useful for your team to review?'}
    created=now()
    try:
        validate(draft,facts['services'])
        if not proposal or not any(s.casefold() in (question+' '+proposal).casefold() for s in facts['services']):
            raise ValueError('Generic proposal')
        kind='Local model'
    except ValueError:
        question,draft=replacement(name,facts['services'])
        validate(draft,facts['services'])
        kind='Service-specific rules'
    return metrics(dict(draft_source=kind,**source,city=city,origin=origin,model=MODEL,facts=facts,points=points,score=sum(points.values()),
                draft=draft,question=question,status='Drafted',created=created.isoformat(),updated=created.isoformat(),
                due=(created+timedelta(days=4)).isoformat()))
