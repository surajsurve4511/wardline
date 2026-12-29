import json
import sqlite3
import csv
import io
from contextlib import contextmanager
from pathlib import Path
from engine import validate, now
from intelligence import metrics
from discovery import key

ROOT=Path(__file__).resolve().parent
DB=ROOT/'wardline.db'

@contextmanager
def connect():
    db=sqlite3.connect(DB,timeout=10)
    try:
        with db:
            yield db
    finally:
        db.close()

def setup(seed=True):
    with connect() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY, identity TEXT UNIQUE, data TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, lead INTEGER, at TEXT, action TEXT, snapshot TEXT);
        """)
        empty=not db.execute('SELECT 1 FROM leads LIMIT 1').fetchone()
    if seed and empty:
        for row in json.loads((ROOT/'sample.json').read_text()):
            add(row)

def event(db,i,at,action,snapshot=None):
    db.execute('INSERT INTO events(lead,at,action,snapshot) VALUES(?,?,?,?)',
               (i,at,action,json.dumps(snapshot,ensure_ascii=False)))

def identity(url,origin):
    return ('sample:' if origin=='Sample' else 'research:')+key(url)

def exists(url):
    with connect() as db:
        return bool(db.execute('SELECT 1 FROM leads WHERE identity=?',(identity(url,'Live'),)).fetchone())

def add(row):
    with connect() as db:
        cur=db.execute('INSERT OR IGNORE INTO leads(identity,data) VALUES(?,?)',
                       (identity(row['url'],row['origin']),json.dumps(row,ensure_ascii=False)))
        if not cur.rowcount:
            return False
        for status,snapshot in [('New',row['url']),('Researched',row['facts']),('Drafted',row['draft'])]:
            event(db,cur.lastrowid,row['created'],status,snapshot)
        return True

def all_rows():
    with connect() as db:
        records=[]
        for i,data in db.execute('SELECT id,data FROM leads ORDER BY id DESC'):
            events=[dict(at=t,action=a,snapshot=json.loads(s)) for t,a,s in db.execute(
                'SELECT at,action,snapshot FROM events WHERE lead=? ORDER BY id',(i,))]
            records.append(dict(id=i,history=events,**json.loads(data)))
        return records

def change(i,action,draft,revision):
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        found=db.execute('SELECT data FROM leads WHERE id=?',(i,)).fetchone()
        if not found:
            raise ValueError('Unknown lead')
        if db.execute('SELECT COUNT(*) FROM events WHERE lead=?',(i,)).fetchone()[0]!=revision:
            raise ValueError('Lead changed. Reload before editing.')
        row=json.loads(found[0])
        if row['status']=='Approved' and action!='Reopen':
            raise ValueError('Reopen before editing')
        if action=='Reopen' and row['status']=='Approved':
            row['status']='Drafted'
        elif action in ('Save','Approve'):
            draft={k:str(draft[k]).strip() for k in ('subject','body','follow_up')}
            validate(draft,row['facts']['services'])
            row['draft']=draft
            if action=='Approve':
                row['status']='Approved'
        else:
            raise ValueError('Invalid action')
        if row.get("scoring_version")==2:
            metrics(row)
        row['updated']=now().isoformat()
        db.execute('UPDATE leads SET data=? WHERE id=?',(json.dumps(row,ensure_ascii=False),i))
        event(db,i,row['updated'],action,row['draft'])

def export(rows,kind):
    if kind=='csv':
        stream=io.StringIO()
        writer=csv.writer(stream)
        fields=['hospital','city','url','origin','model','score','coverage','readiness','status','created','updated','due','question']
        writer.writerow(fields+['services','beds','accreditation','insurance','leader','contact','news'])
        for r in rows:
            f=r['facts']
            values=[r.get(k) for k in fields]+[' | '.join(f['services'])]+[f.get(k) for k in ('beds','accreditation','insurance','leader','contact','news')]
            writer.writerow(["'"+v if isinstance(v,str) and v.lstrip().startswith(('=','+','-','@')) else v for v in values])
        return stream.getvalue().encode('utf-8-sig')
    return json.dumps([{k:r.get(k) for k in ('hospital','url','status','score','points','coverage','readiness','origin','model','draft','due','history')} for r in rows],
                      indent=2,ensure_ascii=False).encode()
