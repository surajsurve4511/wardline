"""Reprocess old records once, with a consistent SQLite backup and event history."""
import json
import sqlite3
import os
from engine import validate,now
from intelligence import enrich,metrics,score,replacement,VERSION
import store

def updated(row,protected=False):
    if row.get('scoring_version')==VERSION:
        return row
    row=row.copy()
    facts=enrich(row['text'],row['facts'])
    points=score(facts)
    row.update(facts=facts,points=points,score=sum(points.values()))
    if not protected and row['origin']=='Live' and row['status']=='Drafted':
        row['question'],row['draft']=replacement(row['hospital'],facts['services'])
        validate(row['draft'],facts['services'])
        row['draft_source']='Service-specific rules'
    return metrics(row)

def migrate():
    with store.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        pending=[]
        for i,data in db.execute('SELECT id,data FROM leads'):
            old=json.loads(data)
            if old.get('scoring_version')==VERSION:
                continue
            protected=db.execute("SELECT 1 FROM events WHERE lead=? AND action IN ('Save','Approve','Reopen')",(i,)).fetchone()
            try:
                new=updated(old,protected)
            except ValueError:
                print('Review manually',i)
                continue
            pending.append((i,old,new))
        if not pending:
            return
        folder=store.DB.parent/'backups'
        folder.mkdir(exist_ok=True,mode=0o700)
        path=folder/('before-v2-'+now().strftime('%Y%m%d-%H%M%S')+'-'+str(os.getpid())+'.db')
        with path.open('xb'):
            pass
        path.chmod(0o600)
        src=sqlite3.connect(str(store.DB))
        out=sqlite3.connect(str(path))
        try:
            src.backup(out)
            if out.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                raise RuntimeError('Backup failed validation')
        finally:
            src.close()
            out.close()
        print('Backup:',path)
        for i,old,new in pending:
            new['updated']=now().isoformat()
            db.execute('UPDATE leads SET data=? WHERE id=?',(json.dumps(new,ensure_ascii=False),i))
            change={'previous_score':old['score'],'score':new['score'],'points':new['points'],'facts':new['facts']}
            if new['draft']!=old['draft']:
                change['draft']=new['draft']
            store.event(db,i,new['updated'],'Evidence review v2',change)
            print(i,old['score'],'->',new['score'],new['hospital'])

if __name__=='__main__':
    migrate()
