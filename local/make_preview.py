"""Create a portable offline desk and sample exports without reading the live DB."""
from pathlib import Path
import json
import tempfile
import store

def generate():
    root=store.ROOT
    static=root/'static'
    with tempfile.TemporaryDirectory() as folder:
        old=store.DB
        try:
            store.DB=Path(folder)/'preview.db'
            store.setup()
            rows=store.all_rows()
        finally:
            store.DB=old
    assert len(rows)==5 and all(r['origin']=='Sample' for r in rows)
    page=(static/'index.html').read_text()
    payload=json.dumps(rows,ensure_ascii=True).replace('<',r'\u003c')
    page=page.replace('<link rel="stylesheet" href="style.css">','<style>'+(static/'style.css').read_text()+'</style>')
    page=page.replace('<script src="desk.js"></script>','<script>window.sample='+payload+';</script><script>'+(static/'desk.js').read_text()+'</script>')
    (root/'Wardline-Preview.html').write_text(page,encoding='utf8')
    (root/'sample').mkdir(exist_ok=True)
    for kind,name in [('csv','hospital_crm_export.csv'),('json','outreach_drafts.json')]:
        (root/'sample'/name).write_bytes(store.export(rows,kind))

if __name__=='__main__':
    generate()
