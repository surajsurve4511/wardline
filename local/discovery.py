"""Public hospital directories only. Cache listing and profile HTML separately."""
import re
import time
import sqlite3
from urllib.parse import urljoin, urlsplit, parse_qs, quote_plus

import httpx
from lxml import html

VAIDAM = 'https://www.vaidam.com'
HEXA = 'https://www.hexahealth.com'
DUCK = 'https://html.duckduckgo.com'
PROFILE = re.compile(r'https://www\.(?:vaidam\.com/hospitals?|hexahealth\.com/[a-z-]+/hospital)/[a-zA-Z0-9_-]+$')
HOSTS = {urlsplit(site).netloc for site in (VAIDAM, HEXA, DUCK)}

def clean(url):
    p = urlsplit(url)
    host = p.netloc.lower()
    if host in ('vaidam.com','hexahealth.com'):
        host = 'www.'+host
    if host not in HOSTS or p.scheme!='https':
        return ''
    return 'https://'+host+p.path.rstrip('/')

def key(url):
    return url.replace('vaidam.com/hospital/', 'vaidam.com/hospitals/')

def candidates(page, base):
    for a in html.fromstring(page).xpath('//a[@href]'):
        target = urljoin(base, a.get('href'))
        redirect = parse_qs(urlsplit(target).query).get('uddg')
        url = clean(redirect[0] if redirect else target)
        if PROFILE.fullmatch(url):
            yield url

def extract(page):
    tree = html.fromstring(page)
    for node in tree.xpath('//script|//style|//nav|//footer|//iframe|//svg|//noscript'):
        node.drop_tree()
    heading = ' '.join(tree.xpath('string(//h1)').split())
    if not 5<=len(heading)<=150 or not re.search('hospital|centre|clinic|health|medical|institute|center',heading,re.I):
        raise ValueError('Missing hospital title')
    txt = ' '.join(' '.join(tree.xpath('//body//text()')).split())
    txt = txt[txt.find(heading):] if heading in txt else txt
    txt = re.split(r'Patient (Reviews|Stories|Testimonials)|Other Hospitals|Similar Hospitals|Frequently Asked Questions',txt,flags=re.I)[0]
    # Skip individual physician cards, preserve subsequent facility sections.
    txt = re.sub(r'(?:List Of )?Top Doctors.*?(?=Team and Special|Infrastructure|Facilities|$)',' ',txt,flags=re.I)
    if len(txt)<160:
        raise ValueError('Incomplete profile')
    return heading,txt[:4800]

class Search:
    def __init__(self, path, log):
        self.log=log
        self.db=sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS cache(url TEXT PRIMARY KEY, at REAL, body TEXT)')
        self.last=0
        self.http=httpx.Client(timeout=12,trust_env=False,headers={'User-Agent':'WardlineLocal/1.0 (hospital profile research)'})

    def close(self):
        self.http.close()
        self.db.close()

    def fetch(self,url):
        hit=self.db.execute('SELECT body FROM cache WHERE url=? AND at>?',(url,time.time()-86400,)).fetchone()
        if hit:
            return hit[0]
        target=url
        for attempt in range(4):
            if not clean(target):
                raise ValueError('External redirect skipped')
            time.sleep(max(0,self.last+1-time.monotonic()))
            self.last=time.monotonic()
            try:
                with self.http.stream('GET',target) as r:
                    if r.is_redirect:
                        target=urljoin(target,r.headers['location'])
                        continue
                    if r.status_code in (502,503,504) and attempt<2:
                        continue
                    r.raise_for_status()
                    body=bytearray()
                    for part in r.iter_bytes():
                        body.extend(part)
                        if len(body)>5_000_000:
                            raise ValueError('Page too large')
                    page=body.decode('utf8',errors='replace')
                if not page.strip():
                    raise ValueError('Empty page')
                with self.db:
                    self.db.execute('DELETE FROM cache WHERE at<?',(time.time()-86400,))
                    self.db.execute('INSERT OR REPLACE INTO cache VALUES (?,?,?)',(url,time.time(),page))
                return page
            except httpx.TransportError:
                if attempt>=1:
                    raise
        raise ValueError('Redirect limit reached')

    def urls(self,city,method):
        slug=city.lower().replace(' ','-')
        va={'delhi':'new-delhi','bengaluru':'bangalore'}.get(slug,slug)
        if method=='duck':
            query='site:vaidam.com/hospital/ OR site:hexahealth.com/'+slug+'/hospital/ hospitals in '+city
            try:
                from ddgs import DDGS
                for result in DDGS(timeout=12).text(query,backend='duckduckgo',max_results=20):
                    u=clean(result.get('href',''))
                    if PROFILE.fullmatch(u):
                        yield u
            except Exception:
                self.log('Using DuckDuckGo HTML search')
            listings=[DUCK+'/html/?q='+quote_plus(query)]
        else:
            listings=[]
        listings.extend([VAIDAM+'/hospitals/india/'+va,HEXA+'/'+slug+'/hospitals'])
        for base in listings:
            self.log('Searching '+urlsplit(base).hostname)
            try:
                yield from candidates(self.fetch(base),base)
            except Exception as exc:
                self.log('Listing unavailable · '+type(exc).__name__)
