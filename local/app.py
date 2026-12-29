"""Single-user local research desk. Run python3 app.py."""
import json
import re
import threading
from wsgiref.simple_server import make_server

import httpx
from pydantic import ValidationError

import store
import assistant
from socketserver import ThreadingMixIn
from wsgiref.simple_server import WSGIServer
from discovery import Search, key, clean, PROFILE
from engine import MODEL, build, infer

HOST='127.0.0.1:8765'
state={'busy':False,'message':'Ready','log':[]}
lock=threading.Lock()

def log(message):
    with lock:
        state['log']=(state['log']+[message])[-30:]
        state['message']=message

def available():
    try:
        with httpx.Client(timeout=2,trust_env=False) as client:
            models=client.get('http://127.0.0.1:11434/api/tags').json()['models']
        return any(m.get('name')==MODEL for m in models)
    except (httpx.HTTPError,ValueError,OSError,KeyError):
        return False

def research(city,method,limit,urls):
    search=None
    saved=skipped=0
    try:
        if not available():
            log('Start Ollama with qwen2.5:3b, then try again.')
            return
        search=Search(store.DB,log)
        seen=set()
        names=set()
        targets=urls if method=='direct' else search.urls(city,method)
        for url in targets:
            if saved>=limit or len(seen)>=limit*4:
                break
            if key(url) in seen:
                continue
            seen.add(key(url))
            if store.exists(url):
                skipped+=1
                continue
            try:
                log('Reading '+url)
                from discovery import extract
                name,text=extract(search.fetch(url))
                if name.casefold() in names:
                    continue
                if method=='duck' and city.lower() not in (name+' '+text+' '+url).lower().replace('-',' '):
                    continue
                src=dict(url=url,hospital=name,text=text)
                log(f'Qwen · {name} ({saved+1}/{limit})')
                for attempt in range(2):
                    try:
                        row=build(src,infer(src),city,'Live')
                        break
                    except (ValidationError,ValueError):
                        if attempt:
                            raise
                        log('Retrying source and draft checks')
                if store.add(row):
                    saved+=1
                    names.add(name.casefold())
                    log('Saved '+name)
            except Exception as exc:
                skipped+=1
                log('Skipped · '+(str(exc)[:120] if type(exc)==ValueError else type(exc).__name__))
        log(f'{saved} new drafts · {skipped} skipped'+(' · Check sources or try another city' if saved<limit else ''))
    except Exception as exc:
        log('Research stopped · '+type(exc).__name__)
    finally:
        if search:
            search.close()
        with lock:
            state['busy']=False

def start(data):
    city=' '.join(data['city'].split()).title()
    limit=int(data['limit'])
    method=data['method']
    if not re.fullmatch('[a-zA-Z][a-zA-Z -]{1,50}',city) or not 1<=limit<=10 or method not in ('duck','directory','direct'):
        raise ValueError('Check city, method and limit')
    urls=[]
    if method=='direct':
        urls=[clean(u) for u in data['urls'].split()]
        if not urls or len(urls)>20 or not all(PROFILE.fullmatch(u) for u in urls):
            raise ValueError('Enter 1–20 Vaidam or HexaHealth hospital profile URLs, one per line.')
    with lock:
        if state['busy'] or model_lock.locked():
            raise ValueError('Local model in use. Try again shortly.')
        state.update(busy=True,message='Checking model',log=[])
    threading.Thread(target=research,args=(city,method,limit,urls),daemon=True).start()

class LocalServer(ThreadingMixIn, WSGIServer):
    daemon_threads=True

model_lock=threading.Lock()

def app(env,respond):
    def send(body,status='200 OK',mime='application/json',headers=()):
        if not isinstance(body,bytes):
            body=json.dumps(body).encode()
        respond(status,[('Content-Type',mime),('Content-Length',str(len(body))),
                        ('Cache-Control','no-store'),('X-Content-Type-Options','nosniff'),
                        ('Content-Security-Policy',"default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"),
                        *headers])
        return [body]
    path=env['PATH_INFO']
    if env.get('HTTP_HOST')!=HOST:
        return send({'error':'Invalid host'},'403 Forbidden')
    try:
        if env['REQUEST_METHOD']=='GET':
            if path in ('/','/style.css','/desk.js'):
                file,mime={'/':('index.html','text/html'),'/style.css':('style.css','text/css'),'/desk.js':('desk.js','text/javascript')}[path]
                return send((store.ROOT/'static'/file).read_bytes(),mime=mime+'; charset=utf-8')
            if path=='/api/model':
                return send(dict(ready=available(),model=MODEL))
            if path=='/api/state':
                with lock:
                    job=state.copy()
                return send(dict(rows=store.all_rows(),job=job))
            if path in ('/export.csv','/export.json'):
                kind=path.split('.')[-1]
                rows=store.all_rows()
                if env.get('QUERY_STRING')=='live':
                    rows=[r for r in rows if r['origin']=='Live']
                filename='hospital_crm_export.csv' if kind=='csv' else 'outreach_drafts.json'
                return send(store.export(rows,kind),mime='text/csv' if kind=='csv' else 'application/json',
                            headers=[('Content-Disposition','attachment; filename='+filename)])
        if env['REQUEST_METHOD']=='POST':
            if env.get('HTTP_ORIGIN')!='http://'+HOST or env.get('CONTENT_TYPE')!='application/json':
                return send({'error':'Local requests only'},'403 Forbidden')
            size=int(env.get('CONTENT_LENGTH') or 0)
            if not 0<size<=32000:
                raise ValueError('Invalid request size')
            data=json.loads(env['wsgi.input'].read(size))
            if path=='/api/query':
                question=data['question'].strip()
                origin=data['origin']
                if not 1<=len(question)<=220 or origin not in ('','Sample','Live'):
                    raise ValueError('Invalid local query')
                if state['busy'] or not model_lock.acquire(blocking=False):
                    raise ValueError('Local model in use. Try quick search.')
                try:
                    filters=assistant.interpret(question)
                    rows=[r for r in store.all_rows() if not origin or r['origin']==origin]
                    return send(dict(ids=assistant.select(rows,filters),filters=filters.model_dump()))
                except (ValueError,httpx.HTTPError,KeyError,TypeError,OSError):
                    raise ValueError('Qwen could not interpret this request. Try quick search.')
                finally:
                    model_lock.release()
            if path=='/api/research':
                start(data)
                return send({'ok':True})
            if path=='/api/change':
                store.change(int(data['id']),data['action'],data['draft'],int(data['revision']))
                return send({'ok':True})
    except (KeyError,TypeError,ValueError,AttributeError) as exc:
        return send({'error':str(exc)},'400 Bad Request')
    return send({'error':'No such route'},'404 Not Found')

if __name__=='__main__':
    store.setup()
    from upgrade import migrate
    migrate()
    with make_server('127.0.0.1',8765,app,server_class=LocalServer) as server:
        print('Wardline is running at http://'+HOST,flush=True)
        server.serve_forever()
