"""Local evidence extraction, independent of the model's ability to enumerate services."""
import re

VERSION=2
NOISE=re.compile(r"restaurant|cuisine|room service|diet on request|self.cooking|airport pickup|parking|hotel|currency exchange|wifi|laundry|cafeteria|spa and wellness|travel insurance|ATM\b|welcome package|food services",re.I)
CLINICAL=re.compile(r"""\b(?:
(?:robotic\s+(?:assisted\s+)?|laparoscopic\s+)?joint\s+replacements?(?:\s+surgery)?|
(?:spine|knee|hip|shoulder|hand|trauma|bariatric|plastic|general|cardiac|cardiothoracic|vascular|gastro[- ]intestinal|laparoscopic|orthopaedic|orthopedic)\s+surger(?:y|ies)|
(?:robotic|advanced)\s+(?:minimal(?:ly)?\s+invasive|laparoscopic|cancer)\s+surger(?:y|ies)|
(?:liver|heart|renal|organ|kidney|bone\ marrow|multi-organ)\s+transplants?(?:\s+unit)?|
(?:Wockhardt\s+)?(?:stroke|heart|critical\s+care)\s+institute|
cardiac\s+cath\s+labs?|(?:medical\s+and\s+surgical\s+|radiation\s+|surgical\s+)?oncology|
(?:medical|surgical)\s+gastroenterology|(?:cancer|fertility)\s+treatment|
(?:interventional\s+)?cardiology|cardiac\s+sciences|neurosurgery|neurology|urology|arthroscopy|
gastroenterology|nephrology|orthop(?:a)?edics?|obstetrics|gyn(?:a)?ecology|IVF\s+cent(?:er|re)|
otorhinolaryngology|ENT|dermatology|ophthalmology|radiology|pulmonology|neonatology|
physiotherapy|rehabilitation|p(?:a)?ediatrics|endocrinology|dentistry|rheumatology|
skin\s+grafting|cancer\s+reconstruction|breast\s+reconstructive\s+surgery|replantation\s+of\s+amputated\s+fingers|rhinoplasty|liposuction|abdominoplasty|
critical\s+care|emergency\s+medicine|minimally\s+invasive\s+surgeries|dialysis|chemotherapy
)\b""",re.I|re.X)
COMPLEX=re.compile(r'transplant|robotic|bariatric|neurosurg|joint replacement|cardiac surgery|cardiothoracic|cardiac cath|spine surg|laparoscop|oncology|cancer treatment|heart institute|cancer reconstruction|reconstructive surgery',re.I)

def clean_text(text):
    return re.sub(r'\b(?:facilities\s+)?Safe in the room\b.*?(?=\b(?:Infrastructure|Team & Specialities|Address & Location|Location|About Hospital)\b|$)',' ',text,flags=re.I|re.S)

def supported(text,match):
    before=text[max(0,match.start()-65):match.start()].lower()
    after=text[match.end():match.end()+42].lower()
    return not (re.search(r'\b(?:upcoming|proposed|planned|former|no|without|not offering|does not offer|will introduce|no longer offers)\b[^.!?;]{0,40}$',before)
                or re.match(r'\s*(?:happened|was first performed|in 19\d\d|is planned|not available|unavailable|not offered)',after)
                or re.search(r'\b(?:first|started|introduced)\b[^.!?]{0,46}$',before) and re.search(r'\b(?:19|20)\d\d\b',after))

def extract(text,candidates=()):
    clean=clean_text(text)
    result={}
    for m in CLINICAL.finditer(clean):
        if not supported(clean,m):
            continue
        label=m[0]
        result.setdefault(label.lower().replace('paedic','pedic').rstrip('s'),label)
    # Allow model-discovered subspecialties only with grounded medical terminology.
    for name in candidates:
        if not name or len(name)>65 or NOISE.search(name) or name not in clean:
            continue
        if not re.fullmatch(r"(?:[\w-]+ ){0,3}(?:ha?ematology|immunology|pathology|psychiatry|obstetric medicine|audiology|paediatric surgery|anesthesiology|radiotherapy|cardiac rehabilitation|allergology)",name,re.I):
            continue
        if any(supported(clean,m) for m in re.finditer(r'(?<!\w)'+re.escape(name)+r'(?!\w)',clean)):
            result.setdefault(name.lower(),name)
    return list(result.values())

def enrich(text,base):
    clean=clean_text(text)
    facts=dict(base)
    facts['services']=extract(clean,base.get('services',[]))
    if not facts['services']:
        raise ValueError('No verified clinical service. Review the source.')
    capacity=re.search(r'\bNumber of beds\s*[:–-]?\s*([\d,]+)',clean,re.I)
    if not capacity:
        capacity=re.search(r'\b([\d,]+)\+?[- ]+(?:bed(?:ded)?s?)\s+(?:multi[\w -]{0,26})?(?:hospital|facility|medical cent(?:er|re))\b',clean,re.I)
    if capacity and capacity[1].replace(',','').isdigit():
        beds=int(capacity[1].replace(',',''))
        if 0<beds<100000:
            facts['beds']=beds
    acc=[]
    for m in re.finditer(r'\b(?:NABH|NABL|JCI)\b',clean):
        context=clean[max(0,m.start()-55):m.end()+45]
        if supported(clean,m) and not re.search(r'(?:not |awaiting |pending |applied for |seeking )(.{0,18})'+m[0]+r'|'+m[0]+r'.{0,20}(?:pending|expired)',context,re.I):
            if 'accredit' in context.lower() or '•' in context:
                acc.append(m[0])
    facts['accreditation']=', '.join(dict.fromkeys(acc)) or None
    insurance=re.search(r'\bcashless (?:facilities|insurance|services|treatment|hospitalisation|hospitalization)|\b(?:tie[- ]?ups? with|empanelled with|partners? with|tied up with)\s+(?:all |numerous |many |several )?insurance companies|insurance companies (?:got |are )?(?:im|em)panelled',clean,re.I)
    facts['insurance']=insurance[0] if insurance and supported(clean,insurance) else None
    if facts.get('leader'):
        position=clean.find(facts['leader'])
        if position<0 or not re.search(r'\b(?:led by|chief executive|chief operating|CEO|COO|chairperson|chairman|director|superintendent|head of)\b',clean[max(0,position-45):position+len(facts['leader'])+45],re.I):
            facts['leader']=None
    leader=re.search(r'\bled by (Dr\.? [A-Z][a-z]+(?: [A-Z][a-z]+){1,3})\b',clean)
    if leader and not facts.get('leader'):
        facts['leader']=leader[0]
    return facts

def score(facts):
    beds=facts.get('beds') or 0
    services=facts['services']
    return {
        'Capacity · 20 max':20 if beds>=300 else 15 if beds>=100 else 10 if beds>=50 else 5 if beds else 0,
        'Clinical breadth · 20 max':min(20,5*len(services)),
        'Complex care · 25 max':25 if any(COMPLEX.search(x) for x in services) else 0,
        'Insurance or cashless services · 20 max':20 if facts.get('insurance') else 0,
        'Accreditation · 15 max':15 if facts.get('accreditation') else 0}

def metrics(row):
    f=row['facts']
    row['scoring_version']=VERSION
    row['coverage']=round(100*sum(bool(f.get(k)) for k in ('services','beds','accreditation','insurance','leader','contact','news'))/7)
    row['readiness']=(20*bool(f['services'])+20*bool(row.get('draft'))+15*bool(f.get('leader'))+
                      30*bool(f.get('contact'))+15*(row['status']=='Approved'))
    return row

WORKFLOWS=[
 ('transplant','authorization dates','How do reviewers check for gaps between successive authorizations?','line up approval letters against admission dates and flag uncovered days'),
 ('joint replacement|knee surg|spine surg|neurosurg','implant records','Who reconciles the implant identifier on the operative note with the billed item before discharge?','compare the implant sticker, theatre note and final invoice, highlighting conflicting identifiers'),
 ('cardiac cath|cardiology|cardiac surgery|heart institute','procedure approvals','If a diagnostic procedure leads to an intervention, who checks whether the original authorization covers the change?','compare the approved procedure with the final cath report and flag changes that may require an amendment'),
 ('reconstruct|skin graft','reconstruction records','How do reviewers link each stage of reconstruction to the corresponding approval?','map procedure notes and billed stages to approval letters and flag missing documents'),
 ('robotic cancer|laparoscopic','surgical documentation','How does the team check whether the approved technique matches the final operative note?','compare the surgical approach on the approval letter with the billed procedure and highlight changes'),
 ('oncology|cancer','treatment cycles','How does billing check that each treatment cycle falls within the approved dates and limits?','match each treatment date to its authorization and highlight any missing approval'),
 ('robotic|laparoscop|bariatric|surgery','surgical billing','When the operative technique changes, how do reviewers confirm the final procedure matches the approval?','compare the operative summary against the preauthorization and highlight wording differences'),
 ('neurology|stroke|rehabilitation','follow-up care','Who checks whether follow-up therapy in the discharge plan is covered by the approval letter?','compare prescribed sessions with the insurer’s approved visits and flag differences'),
 ('.','discharge paperwork','Which supporting documents does the billing team check before releasing the final claim?','compare the discharge summary and itemized bill against a payer checklist and flag missing attachments')]
def replacement(name,services):
    for pattern,topic,question,proposal in WORKFLOWS:
        term=next((s for s in services if re.search(pattern,s,re.I)),None)
        if term:
            break
    draft={'subject':f'{term} | Reviewing {topic}',
           'body':f'Hello {name} team,\n\nYour public profile lists {term}. {question}\n\nOur proposed AI claims assistant could {proposal} for a staff member to verify before discharge.\n\nCould we walk through a fictional case together in ten minutes?\n\nSuraj Surve',
           'follow_up':f'Would a sample {term} claim showing the checks for {topic} help your team evaluate the idea?'}
    return question,draft
