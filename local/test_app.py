import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import app
import store
import engine
import discovery

SOURCE=json.loads(Path(__file__).with_name('sources.json').read_text())[0]
RAW=engine.Analysis(services=['neurosurgery','cardiac surgery','oncology','Invented'],
    beds=750,accreditation='JCI',leader='Dr. Not Real',contact='false@example.org',news='Fake award 2026',
    question='Who reviews the operative report?',proposal='Our AI could compare the bill with the discharge note.')

class TestDesk(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        patcher=patch.object(store,'DB',Path(tmp.name)/'test.db')
        patcher.start()
        self.addCleanup(patcher.stop)
        store.setup(seed=False)
        self.r=engine.build(SOURCE,RAW,'Mumbai','Sample')
        store.add(self.r)

    def call(self,path,data=None,origin='http://'+app.HOST):
        response=[]
        content=json.dumps(data).encode()
        path,_,query=path.partition('?')
        env={'PATH_INFO':path,'QUERY_STRING':query,'REQUEST_METHOD':'POST' if data else 'GET',
             'CONTENT_TYPE':'application/json','HTTP_HOST':app.HOST,'HTTP_ORIGIN':origin,
             'CONTENT_LENGTH':str(len(content)),'wsgi.input':io.BytesIO(content)}
        body=b''.join(app.app(env,lambda status,headers:response.append(status)))
        return int(response[0][:3]),body

    def test_source_validation(self):
        f=self.r['facts']
        for field in ['leader','contact','news']:
            self.assertIsNone(f[field])
        self.assertNotIn('Invented',f['services'])
        self.assertEqual(self.r['score'],75)
        self.assertEqual(engine.verify(RAW.model_copy(update={'beds':75}),SOURCE['text'])['beds'],750)
        self.assertRaises(ValueError,engine.verify,RAW,'neurosurgeryx')
        self.assertRaises(ValueError,engine.validate,dict(self.r['draft'],body='AI claims neurosurgery '+'word '*147),f['services'])
        self.assertRaises(ValueError,engine.validate,dict(self.r['draft'],subject='unsupported'),f['services'])
        self.assertEqual(engine.datetime.fromisoformat(self.r['due'])-engine.datetime.fromisoformat(self.r['created']),engine.timedelta(days=4))

    def test_routes_and_history(self):
        for path in ['/','/style.css','/desk.js','/api/state','/export.csv','/export.json']:
            self.assertEqual(self.call(path)[0],200)
        self.assertEqual(self.call('/wardline.db')[0],404)
        self.assertEqual(json.loads(self.call('/export.json?live')[1]),[])
        self.assertFalse(store.add(self.r))
        self.assertFalse(store.exists(SOURCE['url']))
        data=dict(id=1,revision=3,action='Save',draft=self.r['draft'])
        self.assertEqual(self.call('/api/change',data,'https://example.com')[0],403)
        for rev,action in enumerate(['Save','Approve','Reopen'],3):
            data.update(revision=rev,action=action)
            self.assertEqual(self.call('/api/change',data)[0],200)
            self.assertEqual(self.call('/api/change',data)[0],400)
            if action=='Approve':
                self.assertEqual(self.call('/api/change',dict(data,revision=5,action='Save'))[0],400)
        self.assertEqual(len(store.all_rows()[0]['history']),6)

    def test_discovery(self):
        page='<a href="/hospital/abc">a</a><a href="/hospitals/xyz">b</a><a href="https://example.org/hospital/abc">skip</a>'
        self.assertEqual(len(list(discovery.candidates(page,discovery.VAIDAM))),2)
        for url in ['http://127.0.0.1/','https://www.vaidam.com@localhost/hospital/test','https://example.com/']:
            self.assertEqual(discovery.clean(url),'')
        self.assertEqual(self.call('/api/research',dict(city='Mumbai',method='direct',urls='http://localhost/',limit=2))[0],400)

    def test_pipeline_with_transports(self):
        page='<html><body><h1>'+SOURCE['hospital']+'</h1>'+SOURCE['text']+' Additional text.'*10+'<script>unsafe</script></body></html>'
        def model(client,url,**kwargs):
            self.assertEqual(url,'http://127.0.0.1:11434/api/chat')
            self.assertIn('format',kwargs['json'])
            return httpx.Response(200,request=httpx.Request('POST',url),json={'message':{'content':RAW.model_dump_json()}})
        with patch.object(app,'available',return_value=True),patch.object(discovery.Search,'fetch',return_value=page),patch.object(httpx.Client,'post',model):
            app.research('Mumbai','direct',1,[SOURCE['url']])
            app.research('Mumbai','direct',1,[SOURCE['url']])
        rows=store.all_rows()
        self.assertEqual(len(rows),2)
        self.assertNotIn('unsafe',rows[0]['text'])
        self.assertEqual(len(json.loads(self.call('/export.json?live')[1])),1)
        self.assertTrue(store.exists(SOURCE['url'].replace('/hospitals/','/hospital/')))

    def test_structured_query(self):
        from assistant import Filters
        f=Filters(city="Mumbai",hospital=None,service="cardiology",accreditation="JCI",
                  minimum_beds=300,maximum_beds=None,minimum_fit=75,stage="Drafted",
                  require_email=False,require_leader=False,due_only=False,sort="beds",limit=5)
        with patch('assistant.interpret',return_value=f):
            status,body=self.call('/api/query',dict(question="Cardiology in Mumbai",origin="Sample"))
            self.assertEqual(status,200)
            self.assertEqual(json.loads(body)["ids"],[1])
            self.assertEqual(json.loads(self.call('/api/query',dict(question="Mumbai",origin="Live"))[1])["ids"],[])
            f.require_email=True
            self.assertEqual(json.loads(self.call('/api/query',dict(question="Contact",origin=""))[1])["ids"],[])
        with patch('assistant.interpret',side_effect=ValueError):
            self.assertEqual(self.call('/api/query',dict(question="Mumbai",origin=""))[0],400)
        self.assertFalse(app.model_lock.locked())

    def test_cache(self):
        search=discovery.Search(store.DB,print)
        self.addCleanup(search.close)
        calls=[]
        def remote(req):
            calls.append(req.url)
            return httpx.Response(200,text='Hospital')
        search.http.close()
        search.http=httpx.Client(transport=httpx.MockTransport(remote))
        for _ in range(2):
            self.assertEqual(search.fetch(SOURCE['url']),'Hospital')
        self.assertEqual(len(calls),1)

if __name__=='__main__':
    unittest.main()
